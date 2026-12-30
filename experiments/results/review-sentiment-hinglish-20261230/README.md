# 900 more reviews, mostly Hinglish: no proven gain, 30 December 2026

The plan, the data and the rules were fixed before any score: [`review-sentiment-more-hinglish`](../../recipes/review-sentiment-more-hinglish/README.md). Qwen2.5-1.5B-Instruct, trained twice on one laptop GPU (NVIDIA GeForce RTX 3060 Laptop, 6 GB), each version scored once.

| Test | 1,001 old rows | the same and 900 new rows |
|---|---:|---:|
| **300 sealed reviews (decides)** | **264 (88.0%)** | **268 (89.3%)** |
| English | 90 of 90 | 89 of 90 |
| Hinglish | 99 of 120 | 100 of 120 |
| Hindi | 75 of 90 | 79 of 90 |
| 150 reviews of 28 December (shown only) | 129 | 132 |

**By the rule fixed before the run, it is not shown that the new rows help.** On the 300 they fixed 10 answers and broke 6: a gain of 1.3 points, with a 95% range from -1.3 to 4.0 (paired bootstrap, 10,000 draws). The range includes zero.

Hinglish, the reason for this run, moved by one answer. So more reviews of this kind are probably not the way to close the gap. This run can't say whether a larger model or one trained on more Hindi would.

## Limits

- Every review was written by AI. No customer data, and no person has checked every label.
- One run for each version, one seed. The second version also took more steps (357 against 188).
- The hosted model has not been asked these 300 reviews yet, so this page says nothing about gate 1.

## Files

`old.json` and `more.json`: settings, times and every answer. The runs took 307 and 544 seconds with scoring. The card was slowed down by heat, so the times are no measure of speed.
