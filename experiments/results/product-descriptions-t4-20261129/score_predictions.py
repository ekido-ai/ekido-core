"""Score a product-descriptions predictions file two ways (ekido-internal #188).

Before: the repo gate alone — ekido_core.recipes.passes (ROUGE-L >= the recipe's pass mark).
After:  the same gate PLUS the colour/size factual check of core#153 — an answer fails if
        the colour or size it states differs from the input attributes. Implemented as:
        the answer must contain the input's colour value and size value (case-insensitive,
        whole-phrase); if either is absent, the answer is counted as factually failed.
        (References always state both, so a correct answer can state both too.)

Usage: python3 score_predictions.py predictions.json test.csv
The predictions file is the baselines-shaped JSON: {"samples": [{"reference", "answer", "passed"?}, ...]}
Rows are matched to test.csv by order; test.csv provides the attributes per row.
"""
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ekido-core-fresh" / "packages" / "ekido_core"))
from ekido_core.recipes import passes, score  # noqa: E402

RECIPE = "product-descriptions"


def parse_attributes(text: str) -> dict:
    fields = {}
    for part in text.split("; "):
        if ": " in part:
            k, v = part.split(": ", 1)
            fields[k.strip().lower()] = v.strip()
    return fields


def contains_phrase(text: str, phrase: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(phrase.lower()) + r"(?!\w)", text.lower()) is not None


def main() -> int:
    pred_path, test_path = Path(sys.argv[1]), Path(sys.argv[2])
    data = json.loads(pred_path.read_text(encoding="utf-8"))
    samples = data["samples"]
    with test_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(samples) == len(rows), f"{len(samples)} predictions vs {len(rows)} test rows"

    answers = [s["answer"] for s in samples]
    references = [s["reference"] for s in samples]
    assert all(references[i] == rows[i]["description"] for i in range(len(rows))), "reference order mismatch"

    before = [passes(RECIPE, a, r) for a, r in zip(answers, references)]
    factual_fail = []
    after = []
    for i, (a, row) in enumerate(zip(answers, rows)):
        attrs = parse_attributes(row["attributes"])
        colour_ok = contains_phrase(a, attrs["colour"])
        size_ok = contains_phrase(a, attrs["size"])
        ok = before[i] and colour_ok and size_ok
        after.append(ok)
        if before[i] and not ok:
            factual_fail.append({"index": i, "colour_ok": colour_ok, "size_ok": size_ok,
                                 "colour": attrs["colour"], "size": attrs["size"]})

    n = len(rows)
    print(f"examples: {n}")
    print(f"mean ROUGE-L score: {score(RECIPE, answers, references):.4f}")
    print(f"BEFORE (repo gate only): {sum(before)}/{n} = {sum(before)/n:.3f}")
    print(f"AFTER  (gate + colour/size check): {sum(after)}/{n} = {sum(after)/n:.3f}")
    print(f"passed the gate but failed the factual check: {len(factual_fail)}")
    for f in factual_fail:
        print("  ", f)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
