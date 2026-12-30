Write original, fictional product reviews by Indian online shoppers, to train a small sentiment classifier. Work only in this folder, read nothing outside it, no network, no installs.

Write train2.jsonl: UTF-8 JSON Lines, one object per line: {"text": "...", "label": "positive" | "negative" | "neutral", "lang": "hinglish" | "hindi" | "english"}. "hinglish" is Hindi in Roman letters, often mixed with English. "hindi" is Devanagari.
Exactly 900 rows: hinglish 540 (180 per label), hindi 300 (100 per label), english 60 (20 per label).

Labels: positive = the writer is clearly pleased. negative = the writer is clearly unhappy. neutral = facts or an event without an opinion (delivery, size, colour, a question, "abhi use nahi kiya"). A careful reader must agree with every label. Nothing mixed or ambiguous.

What the model gets wrong today, so what these rows have to teach:
- Hinglish praise read as a complaint and the other way round. Use praise with words that look bad ("koi dikkat nahi aayi", "ek bhi shikayat nahi", "itna sasta aur phir bhi tagda"), and complaints with words that look good ("achha hota agar chalta", "photo mein mast, asal mein bekaar", "paisa vasool to bilkul nahi"), sarcasm only when it is unmistakable.
- Hindi complaints read as neutral: complaints that only describe what broke, without a word of anger.
- Everyday events that are neutral, next to very similar ones that are not.
- Spelling as people type it: bahut, bohot, bht; nahi, nhi, nai; accha, acha, achha; hai, h; kharab, khrab.

Quality
- Every line is its own sentence, written, not made from a template or a script. No two share the same skeleton. A script may only check counts, duplicates and JSON.
- Vary product, length (3 to 40 words), word order, punctuation and reason. The same common words appear under different labels, so no single word gives a label away.
- No real names, companies, brands, phone numbers, emails, addresses or order numbers.

Write it in batches of about 60 and read every batch again: remove rows whose label a careful reader could dispute and rows that sound like an earlier one. At the end run a check: JSON valid, counts per label and language, exact duplicates, and pairs that share more than 70% of their words (replace one of each pair).

Finish with the counts, the result of the checks and how many rows you replaced.
