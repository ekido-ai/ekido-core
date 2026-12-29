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
