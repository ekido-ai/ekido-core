"""Recompute every number in README.md from the saved files. Standard library only; needs no GPU and no model."""
import csv, json, math
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
RECIPE = HERE.parents[1] / "recipes" / "review-sentiment"
lines = lambda name: [json.loads(x) for x in (HERE / name).read_text(encoding="utf-8").splitlines() if x.strip()]
table = lambda name: list(csv.DictReader(open(RECIPE / name, encoding="utf-8-sig", newline="")))
norm = lambda text: " ".join(text.lower().split())


def interval(right, rows, z=1.96):
    """Wilson 95% interval for a share."""
    p, d = right / rows, 1 + z * z / rows
    mid, half = p + z * z / (2 * rows), z * math.sqrt(p * (1 - p) / rows + z * z / (4 * rows * rows))
    return round((mid - half) / d, 3), round((mid + half) / d, 3)


train, test = lines("reviews/train.jsonl"), lines("reviews/test.jsonl")
known = {norm(x["text"]) for x in table("train.csv") + train}
tests = {"150 new reviews": test, "recipe test.csv": table("test.csv"), "mixed-challenge.csv": table("mixed-challenge.csv")}
print("training rows:", len(table("train.csv")), "+", len(train))
for name, rows in tests.items():
    assert not any(norm(x["text"]) in known for x in rows), name

untrained = json.loads((HERE / "baseline.json").read_text(encoding="utf-8"))["untrained"]
trained = json.loads((HERE / "final.json").read_text(encoding="utf-8"))["trained"]
for name, rows in tests.items():
    for label, result in (("untrained", untrained[name]), ("trained", trained[name])):
        # Every saved mistake must be a real row with its real label, and rows - mistakes must be the score.
        real = {(x["label"], x["text"]) for x in rows}
        assert all((want, text) in real for want, _, text in result["wrong"])
        assert result["rows"] == len(rows) == result["right"] + len(result["wrong"])
        print(f"{name:20} {label:9} {result['right']}/{len(rows)} = {result['right'] / len(rows):.3f}, 95% interval {interval(result['right'], len(rows))}")
wrong = lambda r: {text for _, _, text in r["wrong"]}
a, b = wrong(untrained["150 new reviews"]), wrong(trained["150 new reviews"])
print("150 new reviews: fixed by training", len(a - b), "| broken by training", len(b - a))

for name in ("splits-0.5b.jsonl", "splits-1.5b.jsonl", "settings-0.5b.jsonl"):
    groups = defaultdict(list)
    for run in lines(name):
        groups[run["config"]].append(run)
    print(name)
    for config, runs in groups.items():
        assert sorted(r["fold"] for r in runs) == [0, 1, 2], config
        keys = [k for k in ("new_reviews", "old_patterns", "accuracy") if k in runs[0]]
        print("  ", config, {k: round(sum(r[k] for r in runs) / 3, 3) for k in keys}, "peak MB", max((r.get("gpu_peak_mb", 0) for r in runs)))
