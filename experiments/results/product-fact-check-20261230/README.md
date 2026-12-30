# Product facts, 30 December 2026

This is an offline measurement. It changes no recipe, payment or refund rule.

| Answers | all facts, nothing false | facts missing | false or contradicted | unclear | Missing fields across all results | Pass today | ROUGE-L alone >= 0.60 |
|---|---:|---:|---:|---:|---|---:|---:|
| Ours, 60 | 38 | 20 | 0 | 2 | size 7, feature 6, material 5, colour 4 | 46 | 21 |
| Ours, first 50 | 31 | 19 | 0 | 0 | feature 6, material 5, size 4, colour 4 | 39 | 16 |
| Hosted, same 50 | 33 | 0 | 17 | 0 | none | 0 | 0 |

Today the recipe requires colour and size agreement with the reference and ROUGE-L of at least 0.40 per answer. The 0.60 floor applies to the share of answers passing. The last column separately shows the threshold in the ticket. Recomputed pass flags matched all 110 saved flags.

Eight of our answers passed today despite omitting the feature (13, 15, 17) or material (20, 21, 26, 28, 29). All 50 hosted answers stated the five fields. The 17 flagged answers added claims the input did not support. That does not prove the claims are untrue. The hosted model got no example of our style.

## What was measured

The live split follows rows("products") in experiments/e1/ask_api.py. Take every fifth train.csv row starting with row five. Check the prompt or input hash and the reference before scoring. Indices start at zero. Compare the two groups of 50 on identical inputs.

The separate reference test gave "all facts, nothing false" for all 300 training and 60 test references. On test.csv the audit replaced each colour with ultraviolet and each size with 999 cm in separate copies. All 120 changes gave "false or contradicted" with the changed field contradicted. Today's rule also rejected all 120.

The check reads the five input fields. Each is stated, missing or contradicted. A different known value or a direct denial contradicts the field. Added claims are tracked separately, once per distinct matched wording or value. A contradiction or added claim takes priority, then uncertainty, then missing facts. An empty answer misses all five fields.

The word list comes from this one catalogue, with extra spellings, colours, materials, sizes and a short list of claims in fact_check.py. Feature words can have up to two intervening words. The check counts specific properties such as breathability, fit type, leak prevention and shape retention. It treats unquantified praise such as soft, durable, lightweight and stylish as subjective. This choice matters. Eight hosted answers were flagged for breathability alone. Treating it as praise would raise the hosted all-facts count from 33 to 41.

## Review and limits

All 110 answers were read alongside their inputs and results. No person has checked the answers. The rules were adjusted on these same answers. This review found four initial mistakes.

- Ours 54 and 55 named a colour as a material while also naming the expected material. The first check reported only the missing size. Both are now unclear. Their missing sizes count in the field totals.
- Hosted 24 used a broader colour to refer back to a specific shade. The check now allows that later description of the same product.
- Hosted 25 used a material word figuratively. The check now recognises a common metaphor for a surface for creative work.

No other clear mistakes were found under these definitions. Two answers remain unresolved. This is not an independent accuracy estimate. The check does not measure tone, fluency or formatting. It can miss unfamiliar claims, mistake a nearby object's colour for the product's, or misunderstand negation. It does not convert between units. Unclear covers recognised uncertainty and ambiguous wording. An unfamiliar claim can still slip through.

## Reproduce

From the repository root with PYTHONUTF8=1 and PYTHONPATH=packages/ekido_core, run the following with the two saved files available. The hosted model is gemini-3.5-flash-lite, asked without examples; its answers are published with the rest of gate 1.

```text
python experiments/recipes/product-descriptions/fact_check.py experiments/results/live-product-descriptions-20261229/hosted-answers.jsonl <the hosted answers>
python -m unittest experiments/tests/test_product_fact_check.py
```

The first command prints the table and rewrites answers.jsonl. The first 60 lines are ours, including added claims and today's boolean passed flag. The last 50 contain only index, result and fields for the hosted comparison. Neither group includes answer text.

All 10 new tests passed. The other 16 test files ran individually with 110 passes and two skips for tests requiring the separate platform checkout.
