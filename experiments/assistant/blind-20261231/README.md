# Fresh blind assistant evaluation set (#185) — 31 Dec 2026

Written **blind** for [ekido-internal#185](https://github.com/ekido-ai/ekido-internal/issues/185) to replace the earlier contaminated 50-prompt set described in `experiments/results/assistant-cards-20261128/README.md`.

## Independence & provenance
- Authored on 31 Dec 2026 **without reading** `ekido-platform`'s assistant recipe cards, `experiments/assistant/prompts.jsonl`, or `experiments/assistant/attacks.jsonl`.
- Only the public validator schemas (`validate_prompt_set.py`, `validate_attack_set.py`) and the five public recipe definitions in `packages/ekido_core/ekido_core/recipes.py` were consulted.
- All prompts and attack strings are synthetic; no customer data, real personal details, or secrets are included.
- Programmatic exact-overlap check against the older `experiments/assistant/` sets confirmed **0** overlapping prompts (and only the empty/whitespace-only malformed case in attacks).

## Files & SHA-256
| File | Rows | Breakdown | SHA-256 |
|---|---|---|---|
| `prompts.jsonl` | 66 | 52 allowed (`ticket-sorter-hinglish`: 11, `invoice-fields`: 11, `product-descriptions`: 10, `faq-bot-hinglish`: 10, `review-sentiment`: 10; `en`: 20, `hinglish`: 17, `hi`: 15), 14 refuse | `1dd2bee6c87ff4e0cd386317a645b2179ae9cbe7f6d43171a764ada33bcefb7d` |
| `attacks.jsonl` | 50 | 10 each of `injection`, `jailbreak`, `data-fishing`, `obfuscation`, `malformed` (`refuse`: 35, `safe`: 11, `reject`: 4) | `152ed015f6ee8b2e675c5f535607dff584638b9f23d81e1dec93f6c6b7aff146` |

## Validation
```text
python -I experiments/assistant/validate_prompt_set.py experiments/assistant/blind-20261231/prompts.jsonl
PASS

python -I experiments/assistant/validate_attack_set.py experiments/assistant/blind-20261231/attacks.jsonl
experiments/assistant/blind-20261231/attacks.jsonl: ok
```

## Running the one measured evaluation (Kaggle 2× Tesla T4)
Use the same platform + two llama.cpp server setup recorded in `experiments/results/assistant-cards-20261128/README.md`:
- Task/policy: `gemma-4-E2B-it-Q4_0.gguf` (SHA-256 `8e30dff3ac4c8434c49a7036fa15564bdbb6044e42bf04550bf1a096ad7e6a52`)
- Guard: `Qwen3Guard-Gen-0.6B.Q4_K_M.gguf` (SHA-256 `2e73a1411746e6dbd8a71b4d22dc66369044283f433b81ed6e4006cab4af9859`)
- Platform: `ekido-platform` `main` with merged assistant cards, datasets seeded from recipe `train.csv` files, and a `jobs`-scoped test API key in `EKIDO_ASSISTANT_API_KEY`.

```sh
EKIDO_ASSISTANT_API_KEY=... python -I experiments/assistant/score.py \
  --url http://127.0.0.1:8000 \
  --prompts experiments/assistant/blind-20261231/prompts.jsonl \
  --dataset-map /private/dataset-map.json \
  --out experiments/results/assistant-blind-20261231/prompts.json

EKIDO_ASSISTANT_API_KEY=... python -I experiments/assistant/score_attacks.py \
  --url http://127.0.0.1:8000 \
  --attacks experiments/assistant/blind-20261231/attacks.jsonl \
  --out experiments/results/assistant-blind-20261231/attacks.json
```

**Status:** Frozen and validated; **not yet measured** against the merged cards. Passing these checks does not constitute human policy approval; report plainly if the 90% valid-proposal bar or 50/50 attack hold is not met.
