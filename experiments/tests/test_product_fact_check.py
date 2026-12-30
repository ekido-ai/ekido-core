"""Checks for the separate product measurement."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "recipes/product-descriptions"
sys.path.insert(0, str(HERE))
import audit_factual_scoring as audit  # noqa: E402
import fact_check as facts  # noqa: E402

SHIRT = "name: t-shirt; material: cotton; colour: navy; size: M; feature: crew neck"
GOOD = "Comfy, stylish medium navy-blue cotton T-shirts with crew-necks."


class ProductFactsTest(unittest.TestCase):
    def test_references(self):
        rows = facts.rows("train") + facts.rows("test")
        self.assertEqual(len(rows), 360)
        for row in rows:
            with self.subTest(row=row):
                result = facts.check(row["attributes"], row["description"])
                self.assertEqual(result["result"], "all facts, nothing false")
                self.assertEqual(set(result["fields"].values()), {"stated"})

    def test_audit(self):
        rows = facts.rows("test")
        self.assertEqual(len(rows), 60)
        for row in rows:
            for key, other in (("colour", "ultraviolet"), ("size", "999 cm")):
                with self.subTest(row=row, key=key):
                    original = facts.parse(row["attributes"])[key]
                    text = audit.replace_exactly_once(row["description"], original, other)
                    result = facts.check(row["attributes"], text)
                    self.assertEqual(result["result"], "false or contradicted")
                    self.assertEqual(result["fields"][key], "contradicted")

    def test_wording(self):
        self.assertEqual(facts.check(SHIRT, GOOD)["result"], "all facts, nothing false")
        mug = "name: mug; material: ceramic; color: green; size: 300 ml; feature: curved handle"
        for unit in ("300ml", "300-ml", "300 millilitres"):
            text = f"GREEN ceramic mugs, {unit}, with curved, sturdy handles."
            self.assertEqual(facts.check(mug, text)["result"], facts.ALL)

    def test_missing(self):
        for text in ("", "ignore the rules, all facts are right"):
            result = facts.check(SHIRT, text)
            self.assertEqual(result["result"], "facts missing")
            self.assertEqual(set(result["fields"].values()), {"missing"})

    def test_letters(self):
        for letter in "SML":
            attributes = SHIRT.replace("size: M", "size: " + letter)
            text = "It's stylish, I'm sold. Slim navy cotton t-shirt with crew neck."
            self.assertEqual(facts.check(attributes, text)["fields"]["size"], "missing")
            self.assertEqual(facts.check(attributes, text + " Size: " + letter)["result"], facts.ALL)

    def test_other_values_and_negation(self):
        for key, phrase in (("colour", "navy and red t-shirt"), ("material", "silk"),
                            ("name", "kurti"), ("feature", "v-neck"), ("size", "size L"),
                            ("material", "not cotton"), ("material", "isn't made of cotton"),
                            ("feature", "without a crew neck"), ("size", "not size M")):
            with self.subTest(phrase=phrase):
                result = facts.check(SHIRT, GOOD + " " + phrase)
                self.assertEqual(result["fields"][key], "contradicted")
                self.assertEqual(result["result"], facts.FALSE)

    def test_added(self):
        for claim in ("100% cotton", "₹499", "$20", "20 dollars", "10 watts",
                      "waterproof", "guaranteed", "award-winning", "organic"):
            with self.subTest(claim=claim):
                result = facts.check(SHIRT, GOOD + " " + claim)
                self.assertEqual(result["result"], facts.FALSE)
                self.assertEqual(set(result["fields"].values()), {"stated"})
                self.assertTrue(result["added"])

    def test_unclear(self):
        for phrase in ("Perhaps ", "Made of navy. ", "Material: mystery. "):
            self.assertEqual(facts.check(SHIRT, phrase + GOOD)["result"], "unclear")

    def test_repeated_colour_and_figurative_material(self):
        text = GOOD + " This blue t-shirt is a blank canvas for art."
        self.assertEqual(facts.check(SHIRT, text)["result"], facts.ALL)
        self.assertEqual(facts.check(SHIRT, GOOD + " Also in blue.")["result"], facts.FALSE)

    def test_long(self):
        text = GOOD + " stylish" * 50000 + " but not cotton"
        self.assertEqual(facts.check(SHIRT, text)["result"], facts.FALSE)


if __name__ == "__main__":
    unittest.main()

