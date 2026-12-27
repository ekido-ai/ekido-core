"""Chooses training settings for review-sentiment on held-out TRAINING sentences. The test split is never read here."""
import ast, csv, gc, json, math, sys, time
from pathlib import Path
import torch
from ekido_core.recipes import passes, recipe
from ekido_runtime.llm import build_llm, encode, generate_answers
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
CONFIGS = {"now: lr 2e-4, 3 epochs": {}, "lr 1e-4, 3 epochs": {"lr": 1e-4}, "lr 5e-5, 3 epochs": {"lr": 5e-5}, "lr 2e-4, 1 epoch": {"epochs": 1}, "lr 1e-4, 1 epoch": {"lr": 1e-4, "epochs": 1},
           "lr 1e-4, 3 epochs, wd .01, dropout .1": {"lr": 1e-4, "wd": 0.01, "dropout": 0.1}}
out = X / "sweep.jsonl"; done = {(d["config"], d["fold"]) for d in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
def run(name, c, fold):
    t0 = time.time(); tr = [x for x in rows if index[(x["label"], x["text"])] % 3 != fold]
    val = [(lab, i, TRAIN[lab][i].format(product=PRODUCTS[(i + k * 3) % 12])) for lab in TRAIN for i in range(15) if i % 3 == fold for k in range(4)]
    steps = math.ceil(len(tr) * c.get("epochs", 3) / 16)
    spec = json.loads(json.dumps(base_spec)); spec["total_logical_steps"] = steps; spec["max_seq_length"] = LEN
    spec["optimizer"].update(lr=c.get("lr", 2e-4), weight_decay=c.get("wd", 0.0)); spec["lora"]["dropout"] = c.get("dropout", 0.05)
    spec["lr_schedule"]["warmup_steps"] = min(10, max(1, steps // 10))
    ex = {"micro_batch": 8, "accumulation": 2, "amp": "bf16", "grad_checkpointing": False, "attention_impl": "sdpa", "loader_workers": 0}
    model, *_ = build_llm(spec, ex, "cuda", None, with_data=False); tok = model.ekido_tokenizer
    enc = encode(tok, [r.example(x) for x in tr], LEN); fn = lambda idx: {k: v[torch.as_tensor(list(idx)) % len(tr)] for k, v in enc.items()}
    opt = create_optimizer(list(trainable_named_params(model).values()), spec["optimizer"]); model.train()
    for s in range(steps): res = run_logical_step(model, opt, fn, spec, ex, s, len(tr), "cuda")
    ans = generate_answers(model, tok, [r.prompt(t) for _, _, t in val], max_new_tokens=4, max_prompt_tokens=LEN - 4, device="cuda")
    ok = [passes("review-sentiment", a, lab) for a, (lab, _, _) in zip(ans, val)]
    per = {l: round(sum(o for o, v in zip(ok, val) if lang(v[1]) == l) / max(1, sum(lang(v[1]) == l for v in val)), 3) for l in ("english", "hinglish", "hindi")}
    rec = {"config": name, "fold": fold, "steps": steps, "accuracy": sum(ok) / len(ok), "n": len(ok), "by_language": per, "final_loss": res.loss, "seconds": round(time.time() - t0, 1),
           "wrong": sorted({(lab, a.strip(), TRAIN[lab][i]) for o, a, (lab, i, _) in zip(ok, ans, val) if not o})}
    out.open("a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n"); print(name, "| fold", fold, "|", rec["accuracy"], per, rec["seconds"], "s", flush=True)
    del model, opt, enc; gc.collect(); torch.cuda.empty_cache()
for fold in range(3):
    for name, c in CONFIGS.items():
        if (name, fold) not in done: run(name, c, fold)
