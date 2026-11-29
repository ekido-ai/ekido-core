# Issue #188 — product-descriptions: every test prediction, scored before and after the colour/size check

## What this is

The colour/size mismatch check (ekido-ai/ekido-core#153) was audited on references
only. This package holds a trained product-descriptions model's real outputs on the
recipe's full 60-row test set, so the check's false-rejection rate can be measured
on answers a model actually gives. For Arvind's hand-check: every sample is in the
JSON, with its reference and the model's answer.

## The training runs

- **Real flow (the job):** job `91331545-596a-4c4c-8d3f-77fe12cbad76` on
  https://ekido.xyz — the recipe's train.csv uploaded through the Train flow
  (240 train / 60 test split by the platform), ₹116.82 in Razorpay test mode,
  trained 45/45 steps on a Kaggle T4 provider on 2026-11-29 ~02:58 IST. Its final
  check was still running on the platform's CPU verifiers hours later (that slowness
  is internal #189), and the device-side checkpoint was lost when the Kaggle
  session that trained it expired, so the predictions below could not be taken
  from that job's own weights.
- **Prediction run (this file's source):** the same recipe trained on a Kaggle
  Tesla T4 with the runtime's own encoding and the llm-lora/v1 settings
  (Qwen/Qwen2.5-0.5B-Instruct @ 7ae5576, LoRA r16/alpha32/dropout 0.05 on
  q_proj/v_proj, lr 2e-4, 3 epochs over the recipe's 300-row train.csv =
  57 optimiser steps, seed 188), then greedy generation on all 60 test rows with
  `ekido_runtime.llm.generate_answers`. Script: `train_and_predict.py`.
  Loss 1.7132 → 0.1256; training 386.9 s, generation 46.6 s.
  One deviation, recorded in the JSON: micro-batch 4 with 4 accumulation steps
  (same effective batch 16, same step count and LR schedule) because a full
  batch of 16 does not fit a T4's memory in fp32 with this script.

## Scores (the point of the issue)

Scored with ekido-core main's scorer on the saved predictions
(`score_predictions.py`, which also documents the factual check):

- **Before** (repo gate only, ROUGE-L ≥ the recipe's pass mark): **40/60 = 0.667**,
  mean ROUGE-L 0.4408.
- **After** (gate + the colour/size check: the answer must state the input's
  colour and size correctly): **40/60 = 0.667**.
- **Gate-passing answers the colour/size check failed: 0.** On this trained
  model's outputs the check rejects nothing the plain gate accepts — no false
  rejections in the sample. (Two answers that omit the size entirely, indices
  36 and 38, already fail the plain gate, so the check is not what rejects them.)

Note on the run's own summary: the training run computed 38/60 (0.6333, mean
0.4349) in its environment; samples 13 and 16 sit exactly at the pass mark
(ROUGE-L 0.4516) and flip between environments. The numbers above are re-scored
from the saved predictions with this repo's scorer, and the JSON records both.
The before/after result (0 false rejections) is identical under both scorings.

## Files

- `product-descriptions-qwen2.5-0.5b-instruct.json` — the raw predictions file:
  all 60 samples (reference, answer, passed) plus model, revision, dataset
  hashes, eval_set_hash, the real-flow job id and the run provenance.
- `train_and_predict.py` — the run script.
- `score_predictions.py` — before/after scoring, exactly as reported above.
