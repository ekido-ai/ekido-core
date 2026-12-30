"""Does more varied Hinglish and Hindi fix the review model? The plan is in README.md, fixed before any score was seen.

    python run.py --model <folder with Qwen2.5-1.5B-Instruct> --arm old    # the 1,001 rows of 28 December
    python run.py --model <the same folder> --arm more                     # the same rows and train2.jsonl

Each arm trains once and scores once. It refuses to run a second time. Needs a GPU, ekido_core and ekido_runtime.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BEFORE = ROOT / "experiments/results/review-sentiment-1.5b-20261228"
RECIPE = "review-sentiment"
MAX_LEN = 128


def lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def table(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def training_rows(arm: str) -> list[dict]:
    rows = table(ROOT / f"experiments/recipes/{RECIPE}/train.csv") + lines(BEFORE / "reviews/train.jsonl")
    if arm == "more":
        rows += lines(HERE / "train2.jsonl")
    rows = [{"text": x["text"], "label": x["label"]} for x in rows]
    random.Random(7).shuffle(rows)
    return rows


def tests() -> dict[str, list[dict]]:
    """The new file decides. The older one has been looked at, so it is only shown next to it."""
    return {"300 sealed reviews": lines(HERE / "test2.jsonl"), "150 reviews of 28 December": lines(BEFORE / "reviews/test.jsonl")}


def shared(train: list[dict], test: list[dict]) -> int:
    def plain(text: str) -> str:
        return " ".join(text.lower().split())

    seen = {plain(x["text"]) for x in train}
    return sum(plain(x["text"]) in seen for x in test)


def score(rows: list[dict], answers: list[str], passes) -> dict:
    ok = [bool(passes(RECIPE, a, x["label"])) for a, x in zip(answers, rows, strict=True)]
    out = {"rows": len(rows), "right": sum(ok)}
    for key in ("lang", "label"):
        out[key] = {v: f"{sum(o for o, x in zip(ok, rows) if x[key] == v)}/{sum(x[key] == v for x in rows)}" for v in sorted({x[key] for x in rows})}
    out["answers"] = [{"text": x["text"], "label": x["label"], "lang": x["lang"], "answer": a.strip(), "passed": o} for x, a, o in zip(rows, answers, ok)]
    return out


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--model", required=True, type=Path)
    args.add_argument("--arm", required=True, choices=("old", "more"))
    args.add_argument("--out", type=Path, default=HERE / "out")
    got = args.parse_args()
    saved = got.out / f"{got.arm}.json"
    if saved.exists():
        sys.exit(f"{saved} exists: this arm was already scored once")

    import torch
    from ekido_core.recipes import passes, recipe
    from ekido_runtime.llm import build_llm, encode, generate_answers, load_model, load_tokenizer
    from ekido_runtime.trainer import create_optimizer, run_logical_step, trainable_named_params

    began, train, held = time.time(), training_rows(got.arm), tests()
    overlap = {name: shared(train, rows) for name, rows in held.items()}
    if overlap["300 sealed reviews"]:
        sys.exit("a sealed test row is also in training")
    r, steps = recipe(RECIPE), math.ceil(len(train) * 3 / 16)
    # The settings that won on 27 December, unchanged: only the rows differ between the arms.
    spec = json.loads((BEFORE / "config.json").read_text(encoding="utf-8"))["spec"]
    spec.update(total_logical_steps=steps, max_seq_length=MAX_LEN)
    spec["optimizer"].update(lr=2e-4, weight_decay=0.0)
    spec["lora"]["dropout"] = 0.05
    spec["lr_schedule"]["warmup_steps"] = min(10, max(1, steps // 10))
    execution = {"micro_batch": 4, "accumulation": 4, "amp": "bf16", "grad_checkpointing": False, "attention_impl": "sdpa", "loader_workers": 0}
    where = str(got.model)
    model, *_ = build_llm(spec, execution, "cuda", None, with_data=False,
                          loader=lambda s, e, d: (load_tokenizer(where), load_model(where, device=d, dtype=torch.bfloat16)))
    tokenizer = model.ekido_tokenizer
    encoded = encode(tokenizer, [r.example(x) for x in train], MAX_LEN)
    optimizer = create_optimizer(list(trainable_named_params(model).values()), spec["optimizer"])

    def batch(index):
        return {k: v[torch.as_tensor(list(index)) % len(train)] for k, v in encoded.items()}

    model.train()
    for step in range(steps):
        last = run_logical_step(model, optimizer, batch, spec, execution, step, len(train), "cuda")
        if step % 25 == 0:
            print(f"step {step} of {steps}, loss {last.loss:.3f}, {time.time() - began:.0f} s", flush=True)

    def ask(rows):
        return generate_answers(model, tokenizer, [r.prompt(x["text"]) for x in rows], max_new_tokens=4, max_prompt_tokens=MAX_LEN - 4, device="cuda")

    result = {"arm": got.arm, "train_rows": len(train), "steps": steps, "final_loss": last.loss, "rows_also_in_training": overlap,
              "test_sha256": hashlib.sha256((HERE / "test2.jsonl").read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
              "scores": {name: score(rows, ask(rows), passes) for name, rows in held.items()},
              "seconds": round(time.time() - began, 1), "gpu": torch.cuda.get_device_name(0),
              "gpu_peak_mb": torch.cuda.max_memory_allocated() // 2**20, "torch": torch.__version__}
    got.out.mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    for name, s in result["scores"].items():
        print(name, {k: v for k, v in s.items() if k != "answers"}, flush=True)


if __name__ == "__main__":
    main()
