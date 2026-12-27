"""One final run, fixed before any score was seen: the settings that won the 3 splits (Qwen2.5-1.5B-Instruct, old + new data, lr 2e-4,
no weight decay, dropout 0.05, 3 passes), trained on ALL training rows, scored ONCE on files no run has read before."""
import csv, json, math, random, sys, time
from pathlib import Path
import torch
from ekido_core.recipes import passes, recipe
from ekido_runtime.llm import build_llm, encode, generate_answers, load_model, load_tokenizer
from ekido_runtime.trainer import create_optimizer, run_logical_step, trainable_named_params
X = Path(__file__).parent; REC = Path(r"<workspace>\ekido-core\experiments\recipes\review-sentiment"); out = X / "final.json"
if out.exists(): sys.exit("already scored once: not running again")
lines = lambda p: [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]; table = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig", newline="")))
new = lines(X / "data-train/train.jsonl"); tr = [{"text": x["text"], "label": x["label"]} for x in table(REC / "train.csv") + new]; random.Random(7).shuffle(tr)
tests = {"150 new reviews": lines(X / "data-test/test.jsonl"), "recipe test.csv": table(REC / "test.csv"), "mixed-challenge.csv": table(REC / "mixed-challenge.csv")}
norm = lambda t: " ".join(t.lower().split()); seen = {norm(x["text"]) for x in tr}
overlap = {n: sum(norm(x["text"]) in seen for x in t) for n, t in tests.items()}; print("test rows that are also in training:", overlap, flush=True)
r = recipe("review-sentiment"); LEN = 128; MODEL = str(X / "qwen15"); t0 = time.time()
steps = math.ceil(len(tr) * 3 / 16); spec = json.loads((X / "config.json").read_text())["spec"]; spec["total_logical_steps"] = steps; spec["max_seq_length"] = LEN
spec["optimizer"].update(lr=2e-4, weight_decay=0.0); spec["lora"]["dropout"] = 0.05; spec["lr_schedule"]["warmup_steps"] = min(10, max(1, steps // 10))
ex = {"micro_batch": 4, "accumulation": 4, "amp": "bf16", "grad_checkpointing": False, "attention_impl": "sdpa", "loader_workers": 0}
loader = lambda s, e, d: (load_tokenizer(MODEL), load_model(MODEL, device=d, dtype=torch.bfloat16))
model, *_ = build_llm(spec, ex, "cuda", None, with_data=False, loader=loader); tok = model.ekido_tokenizer
ask = lambda t: generate_answers(model, tok, [r.prompt(x["text"]) for x in t], max_new_tokens=4, max_prompt_tokens=LEN - 4, device="cuda")
def score(t, ans):
    ok = [passes("review-sentiment", a, x["label"]) for a, x in zip(ans, t)]; res = {"rows": len(t), "right": sum(ok), "accuracy": round(sum(ok) / len(ok), 3)}
    for k in ("lang", "label"):
        if k in t[0]: res[k] = {v: f"{sum(o for o, x in zip(ok, t) if x[k] == v)}/{sum(x[k] == v for x in t)}" for v in sorted({x[k] for x in t})}
    return res | {"wrong": [[x["label"], a.strip(), x["text"]] for o, a, x in zip(ok, ans, t) if not o]}
enc = encode(tok, [r.example(x) for x in tr], LEN); fn = lambda idx: {k: v[torch.as_tensor(list(idx)) % len(tr)] for k, v in enc.items()}
opt = create_optimizer(list(trainable_named_params(model).values()), spec["optimizer"]); model.train()
for s in range(steps): res = run_logical_step(model, opt, fn, spec, ex, s, len(tr), "cuda")
trained = {n: score(t, ask(t)) for n, t in tests.items()}
rec = {"model": spec.get("model"), "used_model": "Qwen/Qwen2.5-1.5B-Instruct@989aa7980e4cf806f80c7fef2b1adb7bc71aa306", "train_rows": len(tr), "steps": steps, "final_loss": res.loss, "overlap_with_training": overlap, "trained": trained,
       "seconds": round(time.time() - t0, 1), "gpu": torch.cuda.get_device_name(0), "gpu_peak_mb": torch.cuda.max_memory_allocated() // 2**20, "torch": torch.__version__}
out.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
for n, v in trained.items(): print(n, {k: v[k] for k in v if k != "wrong"}, flush=True)
