# Gate 1 Hosted API Comparison — Issue #136 (1 Jan 2027, 11 of 12 complete)

**Interim status: `11/12` Gemini runs complete; only 1 file remains (`reviews-gemini-3.5-flash-lite-6`: `58/150` saved, `92` rows left after the next daily free-tier reset at `13:30 IST`, 2 Jan 2027).**

These files were produced with `python experiments/e1/run_gate1.py experiments/results/gate-1-api-20261231 --service gemini` on the repository's synthetic held-out rows (`150` reviews, `100` support tickets, `60` products). No customer data and no API keys are included.

## Gate 1 Table (`experiments/e1/gate1.py`)

| Task | Our model | Untrained | Trained |
|---|---|---|---|
| reviews | Qwen2.5-1.5B, trained | 95 of 150 | 129 of 150 |
| tickets | Qwen2.5-1.5B, trained (middle of three runs) | 65 of 100 | 81 of 100 |
| products | Qwen2.5-0.5B, trained, as hosted | 0 of 60 | 46 of 60 |

| Task | Hosted model | Examples shown | Passed | Ours minus theirs, points (95% range) | Reading | API price for 1,000 rows |
|---|---|---|---|---|---|---|
| products | gemini-3.1-flash-lite | 6 | 3 of 60 | +71.7 (+56.8 to +81.1) | within 3 points or better | $0.1551 |
| products | gemini-3.1-flash-lite | 0 | 0 of 60 | +76.7 (+63.2 to +85.6) | within 3 points or better | $0.1078 |
| products | gemini-3.5-flash-lite | 0 | 0 of 60 | +76.7 (+63.2 to +85.6) | within 3 points or better | $0.1717 |
| products | gemini-3.5-flash-lite | 6 | 0 of 60 | +76.7 (+63.2 to +85.6) | within 3 points or better | $0.2385 |
| reviews | gemini-3.1-flash-lite | 6 | 150 of 150 | -14.0 (-20.5 to -8.7) | clearly worse | $0.0733 |
| reviews | gemini-3.5-flash-lite | 0 | 149 of 150 | -13.3 (-19.8 to -7.8) | clearly worse | $0.0143 |
| reviews | gemini-3.1-flash-lite | 0 | 145 of 150 | -10.7 (-17.4 to -4.4) | clearly worse | $0.0113 |
| tickets | gemini-3.1-flash-lite | 6 | 97 of 100 | -16.0 (-25.0 to -7.5) | clearly worse | $0.0866 |
| tickets | gemini-3.5-flash-lite | 6 | 95 of 100 | -14.0 (-23.2 to -5.0) | clearly worse | $0.1017 |
| tickets | gemini-3.1-flash-lite | 0 | 90 of 100 | -9.0 (-18.9 to +0.9) | behind, not settled | $0.0157 |
| tickets | gemini-3.5-flash-lite | 0 | 84 of 100 | -3.0 (-13.6 to +7.6) | close, not settled | $0.0190 |

## Product Fact Check (`ekido-core#188`, `fact_check.py`)

Under ROUGE-L word overlap, the hosted models score `0/60`–`3/60` because they phrase descriptions naturally instead of matching reference wording. Scoring all 4 product runs with `experiments/recipes/product-descriptions/fact_check.py` (all 5 `input_sha256` and `reference` values verified against `train.csv[4::5]`) shows the opposite factual picture:

| Answers (all 60 rows) | All facts, nothing false | Missing | False or contradicted | Unclear | Pass today (ROUGE-L) | API price / 1,000 rows |
|---|---:|---:|---:|---:|---:|---:|
| Ours (`Qwen2.5-0.5B`, from `product-fact-check-20261230`) | `38/60` (`63.3%`) | `20` | `0` | `2` | `46/60` | — |
| `gemini-3.1-flash-lite` (6 examples) | **`60/60` (`100.0%`)** | `0` | `0` | `0` | `3/60` | `$0.1551` |
| `gemini-3.5-flash-lite` (6 examples) | `47/60` (`78.3%`) | `1` | `11` | `1` | `0/60` | `$0.2385` |
| `gemini-3.5-flash-lite` (0 examples) | `35/60` (`58.3%`) | `0` | `25` | `0` | `0/60` | `$0.1717` |
| `gemini-3.1-flash-lite` (0 examples) | `28/60` (`46.7%`) | `12` | `20` | `0` | `0/60` | `$0.1078` |

*(On the first 50 rows of this fresh `gemini-3.5-flash-lite` 0-shot run, `fact_check.py` gave `28/50` all-facts / `22/50` false or contradicted, compared to `33/50` / `17/50` on the earlier 30 Dec live sample — run-to-run variance on unprompted added claims.)*

## Error Patterns

- **`tickets` (6 examples):**
  - `gemini-3.1-flash-lite` (`97/100`): all 3 errors were `other` labelled `category: question`.
  - `gemini-3.5-flash-lite` (`95/100`): 4 of 5 errors were `other` labelled `question`; 1 was `other` labelled `order`.
- **`reviews` (0 examples):**
  - `gemini-3.1-flash-lite` (`145/150`): all 5 errors were `neutral` (`2` → `negative`, `3` → `positive`).
  - `gemini-3.5-flash-lite` (`149/150`): the 1 error was `neutral` → `positive`.
- **`reviews` (6 examples):**
  - `gemini-3.1-flash-lite`: **`150/150`** (`0` errors, `$0.0733/1k`).
- **`cut_off`:** `0` across all 11 completed files.

## Remaining 1 File (Paused at Free-Tier Quota)

The local `.part.jsonl` checkpoint is kept out of this PR and will resume automatically on the next run of `run_gate1.py` after the daily free-tier reset:

- `reviews-gemini-3.5-flash-lite-6`: `58/150` saved (`58/58` passed so far; `92` rows remaining)

## Limits

- All rows are synthetic and mostly AI-generated; this does not measure real shop data.
- Prices are the hardcoded estimates in `run_gate1.py`, not verified bills.
- Nothing in this interim PR decides Gate 1; 1 run remains (`reviews-gemini-3.5-flash-lite-6`) and `ekido-internal#136` stays open until the final `12/12` set is reviewed.

## Files and SHA-256

- `products-gemini-3.1-flash-lite-0.json` — `44bc7be26b38f89fed75ec6f2d1b043d3267cd100838e6e1df56650238b961b6`
- `products-gemini-3.1-flash-lite-6.json` — `7665c5325b92900531ade12a5591ec7b4a52e60504252385e71253b3cdc93c3c`
- `products-gemini-3.5-flash-lite-0.json` — `eececbdd5984c1ff97ad1799d9ae16c27a7cfb9098141038c3b3acba7b07be3f`
- `products-gemini-3.5-flash-lite-6.json` — `a9337470977d38c9171bd782a34fd0d18cec69a296c524583a377d5002d60642`
- `reviews-gemini-3.1-flash-lite-0.json` — `85af86685d484f8cbe4f524a712ecaf70b3057129e1acbaa26d2f4707d9c41a0`
- `reviews-gemini-3.1-flash-lite-6.json` — `48cb6dc573b40436dc9f2429e4230cd1102d50e8406350aeaa887101643562dd`
- `reviews-gemini-3.5-flash-lite-0.json` — `47ba1ee2c591de042cfcee33f8c1a38becf02b279ae54a0f30815f781a11c376`
- `tickets-gemini-3.1-flash-lite-0.json` — `c65ec85ce83e4ab352394e002f975e588592da01cfcc73a5bf220e122fb15beb`
- `tickets-gemini-3.1-flash-lite-6.json` — `0bc2de680329c3804074fcbfca7f17cc428a9d15ae068859f147cb38609e0b22`
- `tickets-gemini-3.5-flash-lite-0.json` — `4e11ea49ef817f028cb28dae7913ae425c6b26263682c93b9f7db841feb8d08d`
- `tickets-gemini-3.5-flash-lite-6.json` — `c950da66958c5ff3377e4043b39705e9fb2094f9dbfaa4f247e7680844aeb993`
