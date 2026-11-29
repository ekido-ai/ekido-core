"""Recipes (prompt format and scoring) and the llm-lora/v1 spec rules."""
import json
import unittest

from ekido_core.job_spec import LLM_BASES, spec_problems
from ekido_core.recipes import RECIPES, eval_set_hash, eval_version_document, facts_agree, passes, quote_scoring, recipe, rouge_l, score, score_one, scoring_for_policy, scoring_version

COMMIT = "a" * 40
DIGEST = "b" * 64


def llm_spec(**overrides):
    spec = {
        "template": "llm-lora/v1",
        "recipe_id": "ticket-sorter-hinglish",
        "model": {"id": LLM_BASES[0], "revision": COMMIT},
        "dataset": {"sha256": DIGEST, "bytes": 52_000, "train_rows": 500, "test_rows": 100},
        "lora": {"r": 16, "alpha": 32, "dropout": 0.05, "target_modules": ["q_proj", "v_proj"]},
        "max_seq_length": 256,
        "logical_batch_size": 16,
        "total_logical_steps": 200,
        "seed": 7,
        "optimizer": {"name": "adamw", "lr": 2e-4, "weight_decay": 0.0, "betas": [0.9, 0.999], "eps": 1e-8, "max_grad_norm": 1.0},
        "lr_schedule": {"name": "linear_warmup_linear_decay", "warmup_steps": 10},
    }
    spec.update(overrides)
    return spec


class Recipes(unittest.TestCase):
    def test_five_recipes_with_their_columns_match_the_dataset_checker(self):
        self.assertEqual(
            {k: r.columns for k, r in RECIPES.items()},
            {
                "ticket-sorter-hinglish": ("text", "label"),
                "invoice-fields": ("text", "json"),
                "product-descriptions": ("attributes", "description"),
                "faq-bot-hinglish": ("question", "answer"),
                "review-sentiment": ("text", "label"),
            },
        )

    def test_a_row_becomes_a_prompt_and_a_completion(self):
        example = recipe("ticket-sorter-hinglish").example({"text": "  Mera order abhi tak nahi aaya ", "label": "complaint"})
        self.assertTrue(example["prompt"].endswith("Ticket: Mera order abhi tak nahi aaya\nCategory:"))
        self.assertEqual(example["completion"], " complaint")

    def test_classification_takes_the_first_allowed_label(self):
        self.assertEqual(score_one("ticket-sorter-hinglish", "Refund hai ye, order nahi", "refund"), 1.0)
        self.assertEqual(score_one("ticket-sorter-hinglish", "I think it's a question", "refund"), 0.0)
        self.assertEqual(score_one("review-sentiment", "", "neutral"), 0.0)

    def test_invoice_fields_score_per_field(self):
        want = json.dumps({"vendor": "Sharma Traders", "invoice_no": "INV-7", "date": "2026-11-01", "total": "1180", "gstin": "27ABCDE1234F1Z5"})
        got = 'Here: {"vendor": "sharma traders", "invoice_no": "INV-7", "date": "2026-11-02", "total": "1180", "gstin": "27ABCDE1234F1Z5"}'
        self.assertAlmostEqual(score_one("invoice-fields", got, want), 0.8)
        self.assertEqual(score_one("invoice-fields", "not json", want), 0.0)

    def test_rouge_l(self):
        self.assertEqual(rouge_l("a soft cotton kurta", "a soft cotton kurta"), 1.0)
        self.assertEqual(rouge_l("", "anything"), 0.0)
        self.assertGreater(rouge_l("soft cotton kurta for summer", "a soft cotton kurta"), 0.5)

    def test_mean_score_and_bad_input(self):
        self.assertEqual(score("review-sentiment", ["positive", "negative"], ["positive", "neutral"]), 0.5)
        with self.assertRaises(ValueError):
            score("review-sentiment", ["positive"], [])
        with self.assertRaises(ValueError):
            recipe("make-me-rich")

    def test_each_example_passes_or_fails(self):
        self.assertTrue(passes("review-sentiment", "Positive!", "positive"))
        self.assertFalse(passes("review-sentiment", "negative", "positive"))
        want = json.dumps({"vendor": "A", "invoice_no": "1", "date": "d", "total": "5", "gstin": "g"})
        self.assertTrue(passes("invoice-fields", want, want))
        self.assertFalse(passes("invoice-fields", want.replace('"5"', '"6"'), want))  # One wrong field fails the document.
        self.assertTrue(passes("faq-bot-hinglish", "clinic subah 9 baje khulta hai", "clinic subah 9 baje khulta hai roz"))
        self.assertFalse(passes("faq-bot-hinglish", "pata nahi", "clinic subah 9 baje khulta hai"))

    def test_the_test_set_fingerprint_changes_with_any_row(self):
        rows = [{"text": "accha", "label": "positive"}, {"text": "bura", "label": "negative"}]
        base = eval_set_hash("review-sentiment", rows)
        self.assertEqual(base, eval_set_hash("review-sentiment", [dict(r, extra="ignored") for r in rows]))
        self.assertNotEqual(base, eval_set_hash("review-sentiment", rows[::-1]))
        self.assertNotEqual(base, eval_set_hash("review-sentiment", [dict(rows[0], label="neutral"), rows[1]]))

    def test_plain_words(self):
        self.assertEqual(recipe("invoice-fields").plain_words(50), "At least 70% of your 50 test documents read with every field correct")
        self.assertEqual(recipe("faq-bot-hinglish").plain_words(60), "At least 60% of the answers close to your 60 reference answers")
        self.assertEqual(recipe("ticket-sorter-hinglish").plain_words(100), "At least 80% of your 100 test examples answered correctly")
        self.assertEqual(recipe("product-descriptions").plain_words(60), "At least 60% of the answers close to your 60 reference answers, with the colour and size the reference gives (an answer that names a different colour or size does not count)")


class LlmSpec(unittest.TestCase):
    def test_a_good_spec_passes(self):
        self.assertEqual(spec_problems(llm_spec()), [])

    def test_only_licence_checked_bases(self):
        problems = spec_problems(llm_spec(model={"id": "Qwen/Qwen2.5-3B-Instruct", "revision": COMMIT}))
        self.assertTrue(any("model.id must be one of" in p for p in problems))

    def test_pinned_revision_and_dataset_fingerprint(self):
        problems = spec_problems(llm_spec(model={"id": LLM_BASES[1], "revision": "main"}, dataset={"sha256": "nope", "bytes": 0, "train_rows": 500, "test_rows": 5}))
        joined = "\n".join(problems)
        self.assertIn("model.revision", joined)
        self.assertIn("dataset.sha256", joined)
        self.assertIn("test_rows", joined)
        self.assertIn("bytes", joined)

    def test_recipe_and_length(self):
        joined = "\n".join(spec_problems(llm_spec(recipe_id="x", max_seq_length=10_000)))
        self.assertIn("recipe_id must be one of", joined)
        self.assertIn("max_seq_length", joined)

    def test_missing_sections(self):
        spec = llm_spec()
        del spec["lora"]
        self.assertIn("lora is missing", spec_problems(spec))

    def test_invalid_training_parameters_are_rejected(self):
        valid = llm_spec()
        cases = [
            ("optimizer", "name", "other"), ("optimizer", "lr", "bad"),
            ("optimizer", "eps", float("nan")), ("optimizer", "betas", [1, 0.9]),
            ("optimizer", "weight_decay", -1), ("lora", "r", True),
            ("lora", "alpha", 0), ("lora", "dropout", 1), ("lora", "target_modules", []),
            ("lr_schedule", "name", "linear"), ("lr_schedule", "warmup_steps", -1),
        ]
        for section, key, value in cases:
            with self.subTest(section=section, key=key, value=value):
                invalid = {**valid, section: {**valid[section], key: value}}
                self.assertTrue(any(p.startswith(section + "." + key) for p in spec_problems(invalid)))
        self.assertIn("logical_batch_size cannot exceed dataset.train_rows",
                      spec_problems(llm_spec(logical_batch_size=501)))

    def test_out_of_range_learning_rate_and_warmup_are_rejected(self):
        valid = llm_spec()
        too_fast = {**valid, "optimizer": {**valid["optimizer"], "lr": 0.5}}
        self.assertIn("optimizer.lr must be at most 0.01", spec_problems(too_fast))
        long_warmup = {**valid, "lr_schedule": {**valid["lr_schedule"], "warmup_steps": valid["total_logical_steps"] + 1}}
        self.assertIn("lr_schedule.warmup_steps cannot exceed total_logical_steps", spec_problems(long_warmup))
        self.assertEqual(spec_problems(valid), [])


class ProductFacts(unittest.TestCase):
    REF = "In amber, this aluminium desk lamp has adjustable arm and is available in size 24 cm."

    def test_the_reference_and_a_paraphrase_with_the_same_facts_pass(self):
        self.assertTrue(passes("product-descriptions", self.REF, self.REF))
        self.assertTrue(facts_agree("An amber aluminium desk lamp, 24 cm, with an adjustable arm.", self.REF))

    def test_a_wrong_colour_or_size_scores_zero_however_close_the_words_are(self):
        for wrong in (self.REF.replace("amber", "navy"), self.REF.replace("24 cm", "25 cm"), self.REF.replace("24 cm", "24 mm"),
                      self.REF.replace("amber", "amber and navy"), self.REF + " Also 40 cm."):
            with self.subTest(wrong=wrong):
                self.assertEqual(score_one("product-descriptions", wrong, self.REF), 0.0)
                self.assertFalse(passes("product-descriptions", wrong, self.REF))

    def test_a_missing_colour_or_size_fails_too(self):
        self.assertFalse(facts_agree("A lovely aluminium desk lamp with adjustable arm, 24 cm.", self.REF))
        self.assertFalse(facts_agree("An amber aluminium desk lamp with adjustable arm.", self.REF))

    def test_forms_of_size_that_are_not_a_number_and_unit(self):
        for ref, same, other in (("A navy kurti in size S.", "Navy kurti, size s.", "A navy kurti in size M."),
                                 ("A navy notebook, size A5.", "Size A5 navy notebook.", "A navy notebook, size A4."),
                                 ("Amber linen sheet, size king.", "King size is not it; size king amber sheet.", "Amber linen sheet, size queen."),
                                 ("Green bottle, 1 litre.", "A green bottle of 1 liter.", "Green bottle, 1.5 litre."),
                                 ("Red mat, 180 x 70 cm.", "Red mat, 180x70 cm.", "Red mat, 170 x 70 cm.")):
            with self.subTest(ref=ref):
                self.assertTrue(facts_agree(same, ref))
                self.assertFalse(facts_agree(other, ref))

    def test_ordinary_ways_of_writing_the_same_fact_are_not_rejected(self):  # the six from the review of core#153
        for answer, ref in (("A king size amber linen sheet.", "Amber linen sheet, size king."),
                            ("An amber 24-cm desk lamp.", "An amber desk lamp, size 24 cm."),
                            ("An amber desk lamp of 24 centimetres.", "An amber desk lamp, size 24 cm."),
                            ("A navy kurti, medium size.", "A navy kurti in size medium."),
                            ("A red 3 in 1 charger, 2 m.", "A red charger, 2 m."),
                            ("A soft white cotton towel.", "A soft cotton towel."),
                            ("A red rope, 2 metres, 500 grams.", "A red rope, 2 m, 500 g."),
                            ("An ivory 15-millimeter ribbon.", "An ivory ribbon, 15 mm.")):
            with self.subTest(answer=answer):
                self.assertTrue(facts_agree(answer, ref))

    def test_a_named_size_after_of_or_is_counts(self):  # wording a trained model used, rejected before
        for answer in ("This red tote bag has a size of large.", "A red tote bag whose size is large."):
            with self.subTest(answer=answer):
                self.assertTrue(facts_agree(answer, "A red tote bag, size large."))
                self.assertFalse(facts_agree(answer, "A red tote bag, size medium."))

    def test_the_wider_forms_still_catch_a_different_fact(self):
        for answer, ref in (("A queen size amber linen sheet.", "Amber linen sheet, size king."),
                            ("An amber 25-cm desk lamp.", "An amber desk lamp, size 24 cm."),
                            ("An amber desk lamp of 24 metres.", "An amber desk lamp, size 24 cm."),
                            ("A navy kurti, large size.", "A navy kurti in size medium."),
                            ("A soft white cotton towel.", "A soft blue cotton towel.")):
            with self.subTest(answer=answer):
                self.assertFalse(facts_agree(answer, ref))

    def test_other_recipes_are_not_affected(self):
        faq = "We close at 6 pm; the fee is Rs 500."
        self.assertEqual(score_one("faq-bot-hinglish", faq.replace("6 pm", "9 pm"), faq), rouge_l(faq.replace("6 pm", "9 pm"), faq))
        self.assertFalse(recipe("faq-bot-hinglish").check_facts)

    def test_the_catalogue_references_all_pass_against_themselves_and_have_one_colour_and_one_size(self):
        import csv
        from pathlib import Path
        from ekido_core.recipes import _colours, _sizes

        folder = Path(__file__).resolve().parents[3] / "experiments" / "recipes" / "product-descriptions"
        for name in ("train.csv", "test.csv"):
            for row in csv.DictReader((folder / name).open(encoding="utf-8", newline="")):
                text = row["description"]
                self.assertTrue(passes("product-descriptions", text, text), text)
                self.assertEqual((len(_colours(text)), len(_sizes(text))), (1, 1), text)


class ScoringVersions(unittest.TestCase):
    REF = "In amber, this aluminium desk lamp has adjustable arm and is available in size 24 cm."
    WRONG = REF.replace("amber", "navy")

    def test_a_quote_from_before_versions_is_judged_as_it_was_sold(self):
        self.assertFalse(passes("product-descriptions", self.WRONG, self.REF))  # newest rule
        self.assertTrue(passes("product-descriptions", self.WRONG, self.REF, scoring=1))  # the rule the old quote promised
        self.assertEqual(score_one("product-descriptions", self.WRONG, self.REF, scoring=1), rouge_l(self.WRONG, self.REF))
        self.assertFalse(passes("product-descriptions", self.WRONG, self.REF, scoring=2))
        self.assertEqual(quote_scoring({"quality_terms": {"metric": "rouge_l"}}), 1)
        self.assertEqual(quote_scoring({}), 1)
        self.assertEqual(quote_scoring({"quality_terms": {"scoring": 2}}), 2)
        for junk in (True, "2", 0, -1, 2.0, None):
            self.assertEqual(quote_scoring({"quality_terms": {"scoring": junk}}), 1, junk)

    def test_the_wording_follows_the_version(self):
        r = recipe("product-descriptions")
        self.assertEqual(r.plain_words(60, scoring=1), "At least 60% of the answers close to your 60 reference answers")
        self.assertIn("colour and size", r.plain_words(60))

    def test_other_recipes_have_one_version_and_ignore_a_higher_one(self):
        self.assertEqual(scoring_version(recipe("faq-bot-hinglish")), 1)
        self.assertEqual(scoring_version(recipe("product-descriptions")), 2)
        self.assertEqual(score_one("faq-bot-hinglish", "a b", "a c", scoring=2), score_one("faq-bot-hinglish", "a b", "a c"))

    def test_the_policy_hash_document_names_the_rule_and_old_hashes_do_not_move(self):
        from ekido_core.canonical import document_hash

        old = {"recipe_id": "ticket-sorter-hinglish", "metric": "accuracy", "floor": 0.8, "pass_score": 1.0,
               "labels": ["complaint", "order", "question", "refund", "other"], "instruction": recipe("ticket-sorter-hinglish").instruction}
        self.assertEqual(eval_version_document("ticket-sorter-hinglish"), old)  # no "scoring" key: the hash made before is unchanged
        self.assertEqual(eval_version_document("product-descriptions", scoring=1).get("scoring"), None)
        self.assertEqual(eval_version_document("product-descriptions").get("scoring"), 2)
        self.assertNotEqual(document_hash(eval_version_document("product-descriptions", 1)), document_hash(eval_version_document("product-descriptions", 2)))
        self.assertEqual(eval_version_document("product-descriptions", scoring=9), eval_version_document("product-descriptions"))


class FindTheVersionFromThePolicy(unittest.TestCase):
    def test_each_hash_gives_back_its_version_and_an_unknown_one_is_refused(self):
        from ekido_core.canonical import document_hash

        for version in (1, 2):
            digest = document_hash(eval_version_document("product-descriptions", version))
            self.assertEqual(scoring_for_policy("product-descriptions", digest), version)
        self.assertEqual(scoring_for_policy("ticket-sorter-hinglish", document_hash(eval_version_document("ticket-sorter-hinglish"))), 1)
        for bad in ("0" * 64, "", "x"):
            with self.assertRaises(ValueError):
                scoring_for_policy("product-descriptions", bad)


if __name__ == "__main__":
    unittest.main()
