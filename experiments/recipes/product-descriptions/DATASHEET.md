# Product descriptions dataset

## Source

Fictional product specifications and descriptions created for Ekido issue #26. No external listings, real companies, customer data or product catalogues were used.

## How it was made

An AI coding assistant wrote two small synthetic catalogues, each with ten product categories, explicit materials, sizes and features, and description templates. `experiments/recipes/generate_product_descriptions.py` generates 30 training examples per training product and six test examples per held-out product. No test product name appears in training. Inputs include product name, material, colour, size and feature; outputs describe those supplied values. The audit checks the maximum input similarity to every training row using both sequence similarity and token Jaccard, requiring each to be below 0.85.

The dataset is highly templated and the splits share attribute names and generation rules. The held-out catalogue tests new synthetic product categories; scores on this dataset must never be presented as evidence of generalisation to real catalogues or arbitrary writing styles (in pitches, on the site, or in decks). Before real customers, this recipe still needs a harder, partly human-written test set. ROUGE-L may reward surface similarity rather than factual quality. This test split replaces the earlier near-duplicate split; previous baseline scores used the earlier split and must not be reported as scores on this one.

`python experiments/recipes/product-descriptions/audit_factual_scoring.py` runs a
synthetic scoring stress test on the 60 held-out references. It changes only the
colour or the size in each reference to a deliberately incorrect value, while
keeping the original catalogue input. All 60 altered colours and all 60 altered
sizes pass the current per-example ROUGE-L threshold. These are constructed
counterfactuals, not model outputs or a real-world error rate. This audit detects
the scoring weakness; it does not change the quality gate or establish that any
replacement metric has been validated.

## The fact check (ekido-core #150)

A description now passes only if it states the same colour and the same size as the reference, and no other, **and** reaches the ROUGE-L pass mark. Colours are matched against a fixed list of colour words (`COLOURS` in `recipes.py`); a size is a number with a unit (`24 cm`, `180 x 70 cm`, `1 litre`) or `size` followed by a letter size, a paper size or a word such as `king`. With this rule the audit above reports 0 of 120 altered references passing, and all 360 references pass against themselves.

A size may be written spaced or hyphenated (`24-cm`), with spelled units (`centimetres`), or as `king size` as well as `size king`; a bare `in` is not read as inches. Colour is checked only when the reference states a colour, and size only when it states a size.

What it does not cover: material, features, the product name, a colour that is not in the list, a size written another way, or a description that leaves the colour or size out (that fails, which is intended). It works from the reference answer, not from the input row, so it is only as right as the reference. **Measured on one trained model (29 Nov 2026):** a Qwen2.5-0.5B trained on a T4 passed 40 of 60 test rows, and the check rejected none of the answers that had passed the ROUGE-L mark (`experiments/results/product-descriptions-t4-20261129/`). That is one run on synthetic data, so the rate on other models is still unknown.

## Licence

Created for the Ekido project and contributed under the repository's licence.

## PII check

The examples contain synthetic product attributes and no customer information, personal names, addresses, phone numbers, email addresses or tax identifiers. The dataset validator checks for several PII-shaped patterns; this does not replace an independent content review.

## Label distribution

This is a generation dataset rather than a class-labelled dataset. The 300 training rows are balanced across ten training products and the 60 test rows across ten different held-out products: 30 and 6 examples per product respectively.

## Author

The catalogue, templates and generator were written by an AI coding assistant for Vaibhav Parmar's Ekido issue #26.
