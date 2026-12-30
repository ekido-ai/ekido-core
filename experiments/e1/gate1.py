"""Gate 1 in one table: our trained models against hosted ones, on the same held-out rows (internal #136).

    python experiments/e1/gate1.py <folder with ask_api.py's files>

Our own scores are read from the saved results, never typed in here. The rule of 29 December 2026: within 3 points of a cheap API, and
cheaper to run or able to run on the customer's own device. Clearly worse on all three tasks means a change of direction.
With 60 to 150 rows a task, 3 points are a handful of rows, so every difference comes with its 95% range.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ask_api import RESULTS, TASKS, lines, passes, recipe, rows  # noqa: E402
from ekido_core.recipes import eval_set_hash  # noqa: E402

MARGIN = 0.03


def load(path: str) -> dict:
    return json.loads((RESULTS / path).read_text(encoding="utf-8"))


def ours() -> dict[str, dict]:
    """How many held-out rows our models passed, trained and untrained."""
    reviews = load("review-sentiment-1.5b-20261228/final.json")["trained"]["150 new reviews"]
    before = load("review-sentiment-1.5b-20261228/baseline.json")["untrained"]["150 new reviews"]
    # Three full runs of the ticket model on these rows are saved. The middle one counts, not the best.
    tickets = sorted((load(f)["eval"] for f in ("t4-runtime-delivery/c6-training-a2.json", "two-session-t4-20261121/train-evidence.json",
                                                "two-t4-fault-20261119/evidence.json")), key=lambda x: x["pass_rate"])
    plain = load("baselines/ticket-sorter-hinglish-qwen2.5-1.5b-instruct.json")
    rows_hash = eval_set_hash(TASKS["tickets"], rows("tickets")[1])
    if {x["eval_set_hash"] for x in [*tickets, plain]} != {rows_hash}:
        raise SystemExit("the saved ticket scores are not for these rows")
    hosted = lines(RESULTS / "live-product-descriptions-20261229/hosted-answers.jsonl")
    held = rows("products")[1]
    report = next(x for x in load("live-product-descriptions-20261229/job.json")["signed_reports"] if x["is_final"])
    if [x["reference"].strip() for x in hosted] != [x["description"].strip() for x in held]:
        raise SystemExit("the hosted model's answers are not for these rows")
    count = plain["examples"]
    return {
        "reviews": {"model": "Qwen2.5-1.5B, trained", "rows": reviews["rows"], "passed": reviews["right"], "untrained": before["right"]},
        "tickets": {"model": "Qwen2.5-1.5B, trained (middle of three runs)", "rows": count, "passed": round(tickets[1]["pass_rate"] * count),
                    "untrained": round(plain["pass_rate"] * count)},
        "products": {"model": "Qwen2.5-0.5B, trained, as hosted", "rows": len(held),
                     "passed": sum(passes(TASKS["products"], x["answer"], x["reference"]) for x in hosted),
                     "untrained": round(report["base_comparison"]["reference_accuracy"] * len(held))},
    }


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p, d = k / n, 1 + z * z / n
    middle, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return middle - half, middle + half


def difference(k1: int, n1: int, k2: int, n2: int) -> tuple[float, float, float]:
    """Share 1 minus share 2, with its 95% range (Newcombe). It treats the two as separate samples, which makes the range a little wide here."""
    p1, p2 = k1 / n1, k2 / n2
    (l1, u1), (l2, u2) = wilson(k1, n1), wilson(k2, n2)
    d = p1 - p2
    return d, d - math.hypot(p1 - l1, u2 - p2), d + math.hypot(u1 - p1, p2 - l2)


def verdict(d: float, low: float, high: float) -> str:
    if low >= -MARGIN:
        return "within 3 points or better"
    if high < -MARGIN:
        return "clearly worse"
    return "close, not settled" if d >= -MARGIN else "behind, not settled"


def summary(folder: Path) -> list[dict]:
    own, out = ours(), []
    for path in sorted(folder.glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        mine = own[run["task"]]
        held = rows(run["task"])[1]
        target = recipe(run["recipe_id"]).columns[1]
        if run["rows"] != mine["rows"] or [x["reference"] for x in run["records"]] != [x[target] for x in held]:
            raise SystemExit(f"{path.name}: not a full run on our held-out rows")
        passed = sum(passes(run["recipe_id"], x["answer"], x["reference"]) for x in run["records"])  # scored again, not taken from the file
        d, low, high = difference(mine["passed"], mine["rows"], passed, run["rows"])
        out.append({"task": run["task"], "model": run["model"], "shots": run["shots"], "rows": run["rows"], "passed": passed, "ours": mine["passed"],
                    "difference": d, "low": low, "high": high, "verdict": verdict(d, low, high), "usd_per_1000_rows": run["usd_per_1000_rows"]})
    return out


def main(argv: list[str]) -> int:
    print("| Task | Our model | Untrained | Trained |\n|---|---|---|---|")
    for task, x in ours().items():
        print(f"| {task} | {x['model']} | {x['untrained']} of {x['rows']} | {x['passed']} of {x['rows']} |")
    if not argv:
        return 0
    print("\n| Task | Hosted model | Examples shown | Passed | Ours minus theirs, points (95% range) | Reading | API price for 1,000 rows |\n|---|---|---|---|---|---|---|")
    for x in sorted(summary(Path(argv[0])), key=lambda x: (x["task"], -x["passed"])):
        print(f"| {x['task']} | {x['model']} | {x['shots']} | {x['passed']} of {x['rows']} | {x['difference'] * 100:+.1f} ({x['low'] * 100:+.1f} to {x['high'] * 100:+.1f}) "
              f"| {x['verdict']} | ${x['usd_per_1000_rows']:.4f} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
