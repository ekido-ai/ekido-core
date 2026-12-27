Write original, fictional product reviews by Indian online shoppers for a small sentiment classifier.

Format: a UTF-8 JSON Lines file, one object per line: {"text": "...", "label": "positive" | "negative" | "neutral", "lang": "english" | "hinglish" | "hindi"}. "hinglish" means Hindi written in Roman letters, often mixed with English. "hindi" means Devanagari.

Labels: positive = the writer is clearly pleased. negative = the writer is clearly unhappy. neutral = states facts or an event with no opinion (delivery, size, colour, a question, "not used yet"). Every review must have one label that a careful reader would agree with. No mixed or ambiguous reviews.

Quality
- Every line is a different sentence written by hand, not a template with words swapped. No two lines may share the same sentence skeleton.
- Vary the product, length (3 to 40 words), wording, word order, spelling (real people write "bahut", "bohot", "bht"), punctuation and reason for the opinion. Use many different ways to express each feeling, including indirect ones and negated ones ("not bad at all", "koi shikayat nahi"), and use the same common words across different labels, so a single word never gives the label away.
- No real names, companies, brands, phone numbers, emails, addresses or order numbers.
- Do not generate the lines with a script or a template. Write them. You may use a script only to check counts, duplicates and JSON.

Rules: work only in this folder, read nothing outside it, no network, no installs. Finish with the counts per label and language, and the result of a duplicate check.

Write test.jsonl: exactly 150 reviews, 50 per label, and within each label 16 english, 18 hinglish and 16 hindi. This is an exam for a model you know nothing about: aim for realistic, everyday reviews of fair difficulty, neither trick questions nor only obvious ones.
