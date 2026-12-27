# Review sentiment with Qwen2.5-1.5B and new training reviews, 27–28 December 2026

The hosted job of 27 December, using Qwen2.5-0.5B, scored 76/100 and missed the recipe's 80% bar. These runs ask
whether a larger model, more varied training reviews, or both would help. They ran on one laptop GPU
(NVIDIA GeForce RTX 3060 Laptop, 6 GB) with the project's training code, called directly: no Coordinator, no
verifiers, no payment. Nothing in the recipe was changed.

## Final test

Qwen2.5-1.5B-Instruct, trained once on all 1,001 training rows (188 steps), then scored once.

| Test file | Untrained | Trained | 95% interval, trained |
| --- | ---: | ---: | ---: |
| 150 new reviews | 95/150 (63.3%) | **129/150 (86.0%)** | 79.5% to 90.7% |
| Recipe `test.csv` | 81/100 (81.0%) | 94/100 (94.0%) | 87.5% to 97.2% |
| `mixed-challenge.csv` | 20/24 (83.3%) | 20/24 (83.3%) | 64.1% to 93.3% |

On the 150 new reviews, training fixed 40 answers and broke 6. By language, trained: English 48/48,
Hindi 41/48, Hinglish 40/54. The run took 304 seconds including scoring; the GPU peak was 5,137 MB.

## Choosing the settings

Three splits, average accuracy. "New reviews" are held-out rows of the new training file; "old patterns" are held-out
sentence patterns of the recipe's own training file.

| Model and training rows | New reviews | Old patterns |
| --- | ---: | ---: |
| 0.5B, old rows only (today's recipe) | 52.5% | 73.9% |
| 0.5B, old + new rows | 67.5% | 73.9% |
| 1.5B, old rows only | 74.5% | 92.8% |
| **1.5B, old + new rows** | **85.0%** | **94.4%** |

Both changes helped. Lower learning rate with weight decay and more dropout did not help the 1.5B model on new reviews
(81.3%). `settings-0.5b.jsonl` holds six more settings tried on the 0.5B model.

## What this does not show

- **All reviews were written by AI agents**, not customers: one agent wrote the 501 training reviews and a different
  one the 150 test reviews, from nearly the same brief. No person has checked the labels. This is not evidence of
  accuracy on real reviews.
- **Only the 150 reviews were unseen.** The rows of `test.csv` had been used on 27 December to study the 0.5B model's
  mistakes, before these runs. The opening comment of `scripts/final.py` says no file had been read before; for
  `test.csv` that is wrong. The mixed-challenge set was used for an evaluation on 20 November.
- **Training did not help on mixed reviews**: the untrained model gets the same 20/24.
- **The 80% bar is inside the uncertainty.** The interval for the 150 reviews starts at 79.5%.
- **One final training run, one seed.** Another run could score differently.
- The untrained baseline was scored after the final result was known. It changed no choice.
- A 1.5B job has not been run through the network, checked by verifiers, or run on a T4 here.

## Files

- `final.json`, `baseline.json`: scores and every wrong answer. The `model` field in `final.json` was copied from the
  0.5B job's settings; the model used is in `used_model`.
- `splits-*.jsonl`, `settings-0.5b.jsonl`: one line per run.
- `reviews/`: both review files and the briefs they were written from.
- `scripts/`, `config.json`: what ran. Only local folder names were replaced, by `<workspace>`, and the job's device
  and folder details were left out of `config.json`. The model files are not included.
- `audit.py`: recomputes every number above except times, memory and the split by language, and checks that no test
  row is in training: `python audit.py`.
