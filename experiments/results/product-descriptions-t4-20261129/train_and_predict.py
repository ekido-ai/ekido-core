"""Issue #188: train product-descriptions on the T4 and save every test prediction.

Trains Qwen/Qwen2.5-0.5B-Instruct with the runtime's own encoding and LoRA settings
(ekido_runtime.llm.encode + the llm-lora/v1 spec values used by real jobs), on the
recipe's own train.csv (300 rows), then generates answers for all 60 test.csv rows
with ekido_runtime.llm.generate_answers (greedy, the same generation the repo's
baseline uses) and writes:
  predictions.jsonl  one line per test row: {"index", "attributes", "reference", "answer"}
  summary.json       recipe, model + revision, dataset sha256s, eval_set_hash, counts,
                     pass_rate and mean score under the repo gate, seconds, run_at.

Run with the provider kit's venv python and PYTHONPATH pointing at the kit's
core+runtime packages (or an ekido-workers checkout's packages).
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = Path("/kaggle/working/issue188")
WORK.mkdir(parents=True, exist_ok=True)

from ekido_core.recipes import eval_set_hash, passes, recipe, score  # noqa: E402

RECIPE_ID = "product-descriptions"
MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"
REVISION = "7ae557604adf67be50417f59c2c2f167def9a775"
SEED = 188
MAX_SEQ = 512
EPOCHS = 3
LOGICAL_BATCH = 16
# v4 got past the forward but the backward OOM'd on the fp32 logits gradient
# (16 x 512 x 151936 vocab x 4B = 4.64 GiB). Micro-batch 4 with 4 accumulation
# steps keeps the same effective batch of 16 and the same optimiser schedule;
# only the memory profile changes.
MICRO_BATCH = 4
ACCUM = LOGICAL_BATCH // MICRO_BATCH
LR = 2e-4


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> int:
    import torch
    from ekido_runtime.llm import encode, generate_answers
    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = "cuda"
    r = recipe(RECIPE_ID)
    train_rows = read_csv(HERE / "train.csv")
    test_rows = read_csv(HERE / "test.csv")
    assert len(train_rows) == 300 and len(test_rows) == 60, (len(train_rows), len(test_rows))

    # The kit's bundled runtime has no load_model/load_tokenizer helpers (the repo's
    # runtime does); load directly, with the runtime's own _pretrained settings
    # (fp32 + sdpa attention).
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=REVISION)
    base = AutoModelForCausalLM.from_pretrained(MODEL_ID, revision=REVISION, torch_dtype=torch.float32,
                                                attn_implementation="sdpa").to(device)
    torch.manual_seed(SEED)
    model = get_peft_model(
        base,
        LoraConfig(task_type=TaskType.CAUSAL_LM, r=16, lora_alpha=32, lora_dropout=0.05,
                   target_modules=["q_proj", "v_proj"]),
    ).to(device)
    # Real jobs run with gradient checkpointing on this class of GPU (the runtime's
    # build_llm enables it from the exec config); without it the fp32 activations for
    # batch 16 x 512 OOM a T4 on the first step (v2 run, 2026-11-29).
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    # v3 still OOM'd identically: from_pretrained leaves the model in eval mode, and
    # transformers only checkpoints layers in train mode — so checkpointing never
    # engaged. The runtime's trainer trains in train mode; do the same.
    model.config.use_cache = False
    model.train()
    free, total = torch.cuda.mem_get_info()
    print(f"GPU memory before training: {free/2**30:.2f} GiB free of {total/2**30:.2f} GiB", flush=True)

    encoded = encode(tokenizer, [r.example(row) for row in train_rows], MAX_SEQ)
    n = len(train_rows)
    steps_per_epoch = (n + LOGICAL_BATCH - 1) // LOGICAL_BATCH
    total_steps = steps_per_epoch * EPOCHS
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=LR, weight_decay=0.0, betas=(0.9, 0.999), eps=1e-8)
    warmup = max(1, round(0.1 * total_steps))

    def lr_at(step: int) -> float:
        if step < warmup:
            return LR * (step + 1) / warmup
        return LR * max(0.0, 1.0 - (step - warmup) / max(1, total_steps - warmup))

    started = time.perf_counter()
    step = 0
    order = torch.randperm(n, generator=torch.Generator().manual_seed(SEED)).tolist()
    for epoch in range(EPOCHS):
        for start in range(0, n, LOGICAL_BATCH):
            idx = order[start:start + LOGICAL_BATCH]
            for group in opt.param_groups:
                group["lr"] = lr_at(step)
            opt.zero_grad(set_to_none=True)
            loss_sum = 0.0
            for micro_start in range(0, len(idx), MICRO_BATCH):
                micro_idx = idx[micro_start:micro_start + MICRO_BATCH]
                batch = {k: v[micro_idx].to(device) for k, v in encoded.items()}
                out = model(**batch)
                (out.loss / ACCUM).backward()
                loss_sum += out.loss.item() / ACCUM
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            opt.step()
            opt.zero_grad(set_to_none=True)
            step += 1
            if step % 10 == 0 or step == total_steps:
                print(f"step {step}/{total_steps} loss {loss_sum:.4f}", flush=True)
        order = torch.randperm(n, generator=torch.Generator().manual_seed(SEED + epoch + 1)).tolist()
    train_seconds = time.perf_counter() - started
    print(f"training done: {step} steps in {train_seconds:.1f}s", flush=True)

    started = time.perf_counter()
    prompts = [r.prompt(row[r.columns[0]]) for row in test_rows]
    answers = generate_answers(model, tokenizer, prompts, max_new_tokens=r.max_answer_tokens,
                               max_prompt_tokens=MAX_SEQ - r.max_answer_tokens, device=device)
    gen_seconds = time.perf_counter() - started

    references = [row[r.columns[1]] for row in test_rows]
    passed = [passes(RECIPE_ID, a, ref) for a, ref in zip(answers, references)]
    with (WORK / "predictions.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for i, row in enumerate(test_rows):
            handle.write(json.dumps({"index": i, "attributes": row[r.columns[0]],
                                     "reference": references[i], "answer": answers[i],
                                     "passed_repo_gate": passed[i]}, ensure_ascii=False) + "\n")
    summary = {
        "recipe_id": RECIPE_ID,
        "metric": r.metric,
        "pass_rate": sum(passed) / len(passed),
        "score": score(RECIPE_ID, answers, references),
        "examples": len(test_rows),
        "eval_set_hash": eval_set_hash(RECIPE_ID, test_rows),
        "train_csv_sha256": hashlib.sha256((HERE / "train.csv").read_bytes()).hexdigest(),
        "test_csv_sha256": hashlib.sha256((HERE / "test.csv").read_bytes()).hexdigest(),
        "model": MODEL_ID,
        "model_revision": REVISION,
        "seed": SEED,
        "micro_batch": MICRO_BATCH,
        "accumulation_steps": ACCUM,
        "effective_batch": LOGICAL_BATCH,
        "train_rows": len(train_rows),
        "total_steps": total_steps,
        "device": "Tesla T4",
        "train_seconds": round(train_seconds, 1),
        "generation_seconds": round(gen_seconds, 1),
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (WORK / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
