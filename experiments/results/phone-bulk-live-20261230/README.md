# First bulk runs on a phone, on the live service, 30 Dec 2026

One phone (Nothing A001T, Android 17, on a USB charger and Wi-Fi) answered rows of our own sample set through the live phone service. Before that, the
same app ran against a stand-in server on a laptop, to measure its top speed. Times are the app's own, for one round of rows answered together:
reading the rows and writing the answers, without loading the model, the network or the short rests between rounds. The phone's NPU did the work.

## Live service, trained model

The model is Qwen2.5-0.5B-Instruct, trained on Ekido for product descriptions (46 of 60 in the final check of its job), as an 8-bit GGUF, SHA-256
`ff01e409535b9b7740b0ff0ddf433e07f46591f821f46131aa24fffac89d664d`. Raw rounds: `live-rounds.csv`.

| Run | Rows answered | Time on the phone | Rows a second | Answer tokens a second | Battery temperature |
|---|---|---|---|---|---|
| 16 rows | 16 | 8.1 s | 2.0 | 36 | 35 °C |
| 500 rows, two rounds | 500 | 40.8 s | 12.2 | 222 | 34 °C |

What the server did with them:

| Run | Pieces | Pieces done twice | Rows accepted | Paid (test money) |
|---|---|---|---|---|
| 16 rows | 1 | 0 | 16 | 4 paise |
| 500 rows | 32 | 7 | 388 | 97 paise |

**The 500-row run did not finish.** Seven pieces (112 rows) wait for a second phone to do them too, and only one phone had joined.

## Stand-in server, untrained model

The untrained base model rarely stops by itself, so every row ran to the full 128 tokens. 17 rounds of 256 rows: 586 tokens a second on average,
499 at the slowest, 602 at the fastest (`stand-in-rounds.csv`). This is the total over 256 answers written at the same time. Each single answer
gets about 2 tokens a second.

## What these numbers do not say

- One phone, one chip, short answers of about 18 tokens. The live speed comes from 41 seconds of work, so nothing here shows what heat does over an hour.
- Quality on the phone was not scored. The first answers were read and look right, no more.
- Two phones sharing a run, a phone unplugged midway and the comparison of two phones' answers were not tested.
- The power used was not measured, so there is no cost per row here.
