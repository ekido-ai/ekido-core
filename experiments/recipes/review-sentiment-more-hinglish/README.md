# More Hinglish and Hindi for the review model: the plan

**Not run yet.** This page, both data files and `run.py` were fixed on 30 December 2026, before any score on the new test was seen.

## Why

On the 150 reviews of 28 December our trained Qwen2.5-1.5B got 129 right: English 48/48, Hindi 41/48, Hinglish 40/54. Most of its Hinglish mistakes swap happy and unhappy (8 of 14). A hosted model, gemini-3.1-flash-lite, got 145 of the same 150 without examples (internal gate 1, still being measured). Our model had seen 186 varied Hinglish and 150 varied Hindi reviews.

**The question:** do 900 more varied reviews, mostly Hinglish and Hindi, close that gap with everything else unchanged?

## The two arms

| Arm | Training rows | Settings |
|---|---|---|
| `old` | the 1,001 rows of 28 December | those of 28 December |
| `more` | the same rows and the 900 in `train2.jsonl` | the same |

Both take three passes over their rows, so `more` also takes more steps. The runs therefore can't tell more rows from more steps.

Each arm trains once and is scored once. `run.py` refuses a second time.

## How it is judged, fixed now

1. **The 300 sealed reviews in `test2.jsonl` decide.** The 150 older ones are shown next to them, but don't count: their mistakes led to this plan.
2. **It helped** if `more` gets more of the 300 right than `old` and the 95% range of the paired difference stays above zero. Otherwise: not shown.
3. **For gate 1** the same 300 go to the hosted model, without examples and with six. Within 3 points of it: this task passes on quality. The range is reported too.
4. Scores by language are reported, but nothing is decided from them.
5. Whatever comes out is published, a worse result included.

## What this can't show

- **Every review was written by an AI agent**, not by a customer. One agent wrote the training rows, and one from another company the test. Neither saw the other's rows. No person has checked every label.
- The writer of the training rows comes from the same company as the hosted model it is compared with. The test was written by the other one.
- Three sealed rows are close to rows of the older test (for example "Mere ghar pe delivery ke time papa the..."), and one to an old training
  row ("Utter waste of money"). The writer opened no older file; the same kind of model probably wrote both tests.
- One run for each arm, one seed.
- The brief for the training rows was written after looking at our mistakes on the older 150 reviews. The writer of the sealed test was not told about them.

## Files

- `train2.jsonl`: 900 rows, 540 Hinglish, 300 Hindi, 60 English, the three labels equal in each.
- `test2.jsonl`: 300 rows, 100 for each label; 120 Hinglish, 90 English, 90 Hindi. sha256 `d97710c131418baf4369b7ee4aeb14fe748db74d81c289918a533855dbf8d12b`.
- `train-brief.md`, `test-brief.md`: what the writers were asked.
- `run.py`: both arms.

The hosted model gets the same rows with `python ../../e1/ask_api.py --task reviews-sealed` (its key comes from the environment and is never saved).
