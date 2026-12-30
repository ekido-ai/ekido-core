# One bulk run of 5,000 rows on two phones, on the live service, 30 Dec 2026

The first run on live that two different phones shared. All rows are our own sample set, and the money is test money. The model is the one from
`phone-bulk-live-20261230`: Qwen2.5-0.5B-Instruct trained on Ekido for product descriptions, as an 8-bit GGUF.

- **Phone A:** Nothing A001T, Android 17, MediaTek Dimensity 7300. Its NPU has our own fast engine.
- **Phone B:** OPPO A3 5G (CPH2693), Android 16. It ran on the ordinary processor.

About one piece in six was done by both phones, so that no phone approves its own work. The raw list of every piece, without any text, is `attempts.csv`.
The times and temperatures are the phones' own reports, signed by each phone.

| | Phone A | Phone B |
|---|---|---|
| Pieces accepted | 313 | 53 |
| Rows | 5,000 | 848 |
| Time spent answering | 407 s | 499 s |
| Rows a second while answering | 12.3 | 1.7 |
| Answer tokens a second while answering | 224 | 31 |
| From its first accepted piece to its last | 11 min | 34 min |
| Battery temperature | 32.0 to 36.0 °C | 36.9 to 39.7 °C |
| Paid (test money) | ₹12.50 | ₹2.12 |

## What the server did

- 5,000 of 5,000 rows have an answer. 313 pieces, 53 of them done by both phones, and none of those by the same phone twice.
- All 53 pairs agreed under the service's rule, so nobody was refused pay. Each accepted piece was paid once.
- 19 pieces were handed back because a charger came off (16 by phone A, 3 by phone B). They earned nothing and were given out again.
- The whole run took 73 minutes from upload to the end. Most of that was waiting for phone B, which joined late and was above 40 °C at first.

## How alike the two phones' answers were

Of the 848 rows both phones answered, 465 (55%) have exactly the same text. The middle row shares all of its word pairs. In 86 rows (10%), the two
answers share less than 15% of their word pairs: they are different sentences about the same product. The rule looks at a whole piece, not at one row,
so such rows pass when the rest of the piece agrees.

## What these numbers do not say

- **Quality was not scored.** Two phones agreeing says that both did the work, not that the answers are good.
- Phone B was slow for two reasons that this run can't separate: its engine, and heat. It rested about three times as long as it worked.
- Two phones of two kinds, one run. The power used was not measured.
- No phone tried to cheat here. That is covered only by the service's own tests.
