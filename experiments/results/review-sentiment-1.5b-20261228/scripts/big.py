"""The same test as newdata.py with Qwen2.5-1.5B-Instruct, its frozen weights in bf16 so it fits a 6 GB GPU.

Does adding the new reviews help? Scored on held-out training sentences and held-out new reviews. No test file is read here."""
import ast, csv, gc, json, math, random, sys, time
from pathlib import Path
import torch
from ekido_core.recipes import passes, recipe
from ekido_runtime.llm import build_llm, encode, generate_answers, load_model, load_tokenizer
from ekido_runtime.trainer import create_optimizer, run_logical_step, trainable_named_params
X = Path(__file__).parent; REC = Path(r"<workspace>\ekido-core\experiments\recipes")
base_spec = json.loads((X / "config.json").read_text())["spec"]
tree = ast.parse((REC / "generate_review_sentiment.py").read_text(encoding="utf-8"))
TRAIN = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "TRAIN")
PRODUCTS = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "PRODUCTS")
index = {(lab, pat.format(product=p)): i for lab, pats in TRAIN.items() for i, pat in enumerate(pats) for p in PRODUCTS}
rows = list(csv.DictReader(open(REC / "review-sentiment/train.csv", encoding="utf-8-sig", newline="")))
r = recipe("review-sentiment"); LEN = 128
lang = lambda i: "english" if i < 5 else "hinglish" if i < 11 else "hindi"
new = [json.loads(l) for l in open(X / "data-train/train.jsonl", encoding="utf-8") if l.strip()]
# Every third new review of each label and language is held out in turn, so no run is scored on a review it trained on.
seen = {}; new_fold = []
for x in new: k = (x["label"], x["lang"]); new_fold.append(seen.get(k, 0) % 3); seen[k] = seen.get(k, 0) + 1
CONFIGS = {"1.5B, old + new data": {"use": "both"}, "1.5B, old data only": {"use": "old"}, "1.5B, old + new data, wd .01, dropout .1, lr 1e-4": {"use": "both", "lr": 1e-4, "wd": 0.01, "dropout": 0.1}}
MODEL = str(X / "qwen15")
loader = lambda spec, ex, device: (load_tokenizer(MODEL), load_model(MODEL, device=device, dtype=torch.bfloat16))
out = X / "big.jsonl"; done = {(d["config"], d["fold"]) for d in map(json.loads, out.read_text(encoding="utf-8").splitlines())} if out.exists() else set()
def run(name, c, fold):
    t0 = time.time(); old_tr = [x for x in rows if index[(x["label"], x["text"])] % 3 != fold]; new_tr = [{"text": x["text"], "label": x["label"]} for x, f in zip(new, new_fold) if f != fold]
    tr = {"old": old_tr, "new": new_tr, "both": old_tr + new_tr}[c["use"]]; random.Random(7).shuffle(tr)
    val = [("old patterns", lang(i), lab, TRAIN[lab][i].format(product=PRODUCTS[(i + k * 3) % 12])) for lab in TRAIN for i in range(15) if i % 3 == fold for k in range(4)]
    val += [("new reviews", x["lang"], x["label"], x["text"]) for x, f in zip(new, new_fold) if f == fold]
    steps = math.ceil(len(tr) * 3 / 16); spec = json.loads(json.dumps(base_spec)); spec["total_logical_steps"] = steps; spec["max_seq_length"] = LEN
    spec["optimizer"].update(lr=c.get("lr", 2e-4), weight_decay=c.get("wd", 0.0)); spec["lora"]["dropout"] = c.get("dropout", 0.05); spec["lr_schedule"]["warmup_steps"] = min(10, max(1, steps // 10))
    ex = {"micro_batch": 4, "accumulation": 4, "amp": "bf16", "grad_checkpointing": False, "attention_impl": "sdpa", "loader_workers": 0}
    model, *_ = build_llm(spec, ex, "cuda", None, with_data=False, loader=loader); torch.cuda.reset_peak_memory_stats(); tok = model.ekido_tokenizer
    enc = encode(tok, [r.example(x) for x in tr], LEN); fn = lambda idx: {k: v[torch.as_tensor(list(idx)) % len(tr)] for k, v in enc.items()}
    opt = create_optimizer(list(trainable_named_params(model).values()), spec["optimizer"]); model.train()
    for s in range(steps): res = run_logical_step(model, opt, fn, spec, ex, s, len(tr), "cuda")
    ans = generate_answers(model, tok, [r.prompt(v[3]) for v in val], max_new_tokens=4, max_prompt_tokens=LEN - 4, device="cuda")
    ok = [passes("review-sentiment", a, v[2]) for a, v in zip(ans, val)]
    acc = lambda f: (lambda p: round(sum(p) / len(p), 3) if p else None)([o for o, v in zip(ok, val) if f(v)])
    rec = {"config": name, "fold": fold, "train_rows": len(tr), "steps": steps, "old_patterns": acc(lambda v: v[0] == "old patterns"), "new_reviews": acc(lambda v: v[0] == "new reviews"),
           "new_by_language": {l: acc(lambda v, l=l: v[0] == "new reviews" and v[1] == l) for l in sorted({x["lang"] for x in new})}, "seconds": round(time.time() - t0, 1), "final_loss": res.loss, "gpu_peak_mb": torch.cuda.max_memory_allocated() // 2**20, "lora_dtype": str(next(iter(trainable_named_params(model).values())).dtype),
           "wrong": sorted({(v[2], a.strip(), v[3]) for o, a, v in zip(ok, ans, val) if not o})}
    out.open("a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n"); print(name, "| fold", fold, "| old patterns", rec["old_patterns"], "| new reviews", rec["new_reviews"], rec["new_by_language"], rec["seconds"], "s, GPU", rec["gpu_peak_mb"], "MB,", rec["lora_dtype"], flush=True)
    del model, opt, enc; gc.collect(); torch.cuda.empty_cache()
for fold in range(3):
    for name, c in CONFIGS.items():
        if (name, fold) not in done: run(name, c, fold)
