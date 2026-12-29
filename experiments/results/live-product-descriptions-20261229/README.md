# A paid job that passed on the live site, 29 December 2026

The first job to pass on the new server: paid in Razorpay test mode, trained on one laptop GPU, checked by two verifiers, settled. `job.json` holds the job's state changes and both signed reports, copied from the live database.

| What | Value |
|---|---|
| Recipe and base model | `product-descriptions`, Qwen2.5-0.5B-Instruct |
| Data | `experiments/recipes/product-descriptions/train.csv`: 240 rows to train, 60 to test |
| Trained on | RTX 3060 Laptop, 45 steps, 3 min 12 s |
| Result | 47 of 60 passed (78%); the bar is 60%; the untrained model passed 0 |
| Final check | 45 minutes, on the server's two CPUs, both verifiers at once |
| Payment | ₹116.82 in test mode: ₹89.10 provider, ₹9.90 Ekido, ₹17.82 GST |

**Read it with care**
- The 60 test rows come from the same file as the training rows, so they share products with them. This is easier than new products from a real shop.
- No real money moved. The team ran both verifiers.
- Both verifiers ran two CPU threads each. They were set to one afterwards; the effect on the server has not been measured.

## The same model, hosted

On the same day the live server converted this model to a 16-bit GGUF, published it by itself, and answered the job's 60 test questions with it. `hosted-answers.jsonl` has every answer.

| What | Value |
|---|---|
| Passed, hosted copy | 46 of 60, mean ROUGE-L 0.481 |
| Passed, in the final check | 47 of 60, mean ROUGE-L 0.489 |
| Time for one answer | median 2.05 s, at most 3.03 s, one question at a time on two CPUs |
| Converting | 29 s, 994,154,080 bytes, SHA-256 `02a9345491d2a405ee42a79faa96090a09d17e6c46d8cc7a1c4a9dbea41b27bf` |

- The rows are the exact test set of the job: their hash is the `eval_set_hash` in the signed reports. They are rows 5, 10, 15 and so on of `train.csv`.
- The questions went straight to the engine on the server, in the form the Inference service sends them. A request with a customer's API key was not part of this test.
- One answer fewer passed. The checkers used 32-bit weights and the hosted copy uses 16-bit ones, which may be the reason. That was not tested, and the checkers' own answers were not kept, so the two can't be compared row by row.
