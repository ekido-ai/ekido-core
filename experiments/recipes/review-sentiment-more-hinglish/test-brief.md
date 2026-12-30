Write original, fictional product reviews by Indian online shoppers. They are the sealed final test for a small sentiment classifier. Work only in this folder, read nothing outside it, no network, no installs. You must not look for training data or older tests.

Write test2.jsonl: UTF-8 JSON Lines, one object per line: {"text": "...", "label": "positive" | "negative" | "neutral", "lang": "english" | "hinglish" | "hindi"}. "hinglish" is Hindi in Roman letters, often mixed with English. "hindi" is Devanagari.
Exactly 300 rows: 100 per label, and within each label 30 english, 40 hinglish, 30 hindi.

Labels: positive = the writer is clearly pleased. negative = the writer is clearly unhappy. neutral = facts, an event or a question without an opinion. Every label must be one a careful reader agrees with. Nothing mixed, ambiguous or sarcastic in a way that could be misread.

Write as real shoppers type: short and long (3 to 40 words), with and without punctuation, different spellings, different reasons, indirect praise and complaints as well as direct ones, negations. Not harder or easier on purpose than real reviews. The same common words appear under different labels. Every line is its own sentence, not a template and not made by a script; a script may only check counts, duplicates and JSON. No real names, companies, brands, phone numbers, emails, addresses or order numbers.

Then check yourself: read all 300 again without looking at the label, decide the label anew, and replace every row where you hesitate. Check counts, exact duplicates and pairs that share more than 60% of their words.

Finish with the counts, how many rows you replaced and the sha256 of test2.jsonl.
