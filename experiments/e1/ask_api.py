"""Ask a hosted model the same held-out questions our trained models were scored on (gate 1, internal #136), and save every answer.

    E1_API_KEY=... python experiments/e1/ask_api.py --task reviews --model <name> --shots 6 --max-usd 1 \
        --usd-in 0.10 --usd-out 0.40 --out <folder>/reviews-<name>-6.json

Works with any service that speaks the OpenAI chat format (`--base-url`). The key comes from the environment only and is never written.
`--shots 0` asks with our plain prompt; `--shots 6` also shows six of our training rows, so the model knows the format we score.
It stops before the next question once the given prices put the run past `--max-usd`.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages/ekido_core"))
from ekido_core.recipes import passes, recipe  # noqa: E402

DATA, RESULTS = ROOT / "experiments/recipes", ROOT / "experiments/results"
TASKS = {"reviews": "review-sentiment", "reviews-sealed": "review-sentiment", "tickets": "ticket-sorter-hinglish", "products": "product-descriptions"}
SEED = 20261230


def table(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line.strip()]


def rows(task: str) -> tuple[list[dict], list[dict]]:
    """(training rows, held-out rows): exactly the ones behind the scores of our own models."""
    if task == "reviews":
        new = RESULTS / "review-sentiment-1.5b-20261228/reviews"
        return table(DATA / "review-sentiment/train.csv") + lines(new / "train.jsonl"), lines(new / "test.jsonl")
    if task == "reviews-sealed":  # the same training rows, a test no model has been scored on yet: recipes/review-sentiment-more-hinglish
        return rows("reviews")[0], lines(DATA / "review-sentiment-more-hinglish/test2.jsonl")
    if task == "tickets":
        return table(DATA / "ticket-sorter-hinglish/train.csv"), table(DATA / "ticket-sorter-hinglish/test.csv")
    every = table(DATA / "product-descriptions/train.csv")  # the live job of 29 December held back every fifth row
    return [r for i, r in enumerate(every, 1) if i % 5], [r for i, r in enumerate(every, 1) if i % 5 == 0]


def examples(task: str, count: int) -> list[dict]:
    """Training rows to show, the same ones every time, and for a sorting task as even over the labels as possible."""
    r = recipe(TASKS[task])
    train, _ = rows(task)
    pool = random.Random(SEED).sample(train, len(train))
    if not r.labels:
        return pool[:count]
    by_label = [[row for row in pool if row[r.columns[1]].strip().lower() == label] for label in r.labels]
    return [group[turn] for turn in range(count) for group in by_label if turn < len(group)][:count]


def messages(task: str, value: str, shown: list[dict]) -> list[dict]:
    r = recipe(TASKS[task])
    talk = []
    for row in shown:
        talk += [{"role": "user", "content": r.prompt(row[r.columns[0]])}, {"role": "assistant", "content": row[r.columns[1]].strip()}]
    return [*talk, {"role": "user", "content": r.prompt(value)}]


def ask(url: str, key: str, body: dict, tries: int = 4, busy_wait: float = 0) -> dict:
    """`busy_wait`: the least seconds to wait after "too many requests". A free plan counts by the minute, so a short wait is wasted there."""
    for turn in range(tries):
        wait = 2.0 ** turn
        request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return json.loads(reply.read(2_000_000))
        except urllib.error.HTTPError as error:
            with error:
                said = error.read(400).decode("utf-8", "replace")
                asked_for = error.headers.get("Retry-After") or ""
            if error.code not in (408, 429, 500, 502, 503, 504) or turn == tries - 1:
                raise SystemExit(f"the service said {error.code}: {said}") from None
            if error.code == 429:
                wait = min(max(wait, busy_wait, float(asked_for) if asked_for.isdigit() else 0), 90)
        except (urllib.error.URLError, TimeoutError):
            if turn == tries - 1:
                raise SystemExit("the service can't be reached") from None
        time.sleep(wait)
    raise AssertionError


def output_tokens(usage: dict) -> int | None:
    """What is charged as output. Gemini leaves its thinking out of completion_tokens but charges for it: it shows only in the total."""
    into, out, total = (usage.get(name) for name in ("prompt_tokens", "completion_tokens", "total_tokens"))
    return out if None in (into, out, total) else max(out, total - into)


def run(args: argparse.Namespace, key: str) -> dict:
    r = recipe(TASKS[args.task])
    source, target = r.columns
    train, test = rows(args.task)
    test, shown = test[: args.limit], examples(args.task, args.shots)
    seen = {row[source].strip() for row in train}
    overlap = sum(row[source].strip() in seen for row in test)
    # A free plan can stop us halfway through a day: every answer is kept at once, and the next run asks only what is missing.
    kept, per_minute = getattr(args, "kept", None), getattr(args, "per_minute", None)
    records = lines(kept)[: len(test)] if kept and kept.exists() else []
    if any(x["reference"] != row[target] or x["asked_for"] != args.model for x, row in zip(records, test)):
        raise SystemExit(f"{kept} holds other answers")
    spent = sum(x["input_tokens"] * args.usd_in + x["output_tokens"] * args.usd_out for x in records) / 1e6

    def one(row: dict) -> dict:
        body = {"model": args.model, "messages": messages(args.task, row[source], shown), "temperature": 0,
                "max_tokens": max(16, r.max_answer_tokens), **json.loads(args.extra)}
        start = time.monotonic()
        patience = {"tries": 8, "busy_wait": 20} if per_minute else {}
        reply = ask(args.base_url.rstrip("/") + "/chat/completions", key, body, **patience)
        choice, usage = reply["choices"][0], reply.get("usage") or {}
        answer = choice["message"].get("content") or ""
        return {"input_sha256": hashlib.sha256(row[source].encode()).hexdigest(), "answer": answer, "reference": row[target],
                "passed": passes(r.recipe_id, answer, row[target]), "input_tokens": usage.get("prompt_tokens"), "output_tokens": output_tokens(usage),
                "asked_for": args.model, "finish": choice.get("finish_reason"), "model": reply.get("model"), "milliseconds": round((time.monotonic() - start) * 1000)}

    with ThreadPoolExecutor(args.at_once) as pool:
        for at in range(len(records), len(test), args.at_once):
            began = time.monotonic()
            if spent > args.max_usd:
                raise SystemExit(f"stopped at {len(records)} rows: ${spent:.4f} is past --max-usd")
            for record in pool.map(one, test[at: at + args.at_once]):
                if record["input_tokens"] is None or record["output_tokens"] is None:
                    raise SystemExit("the service doesn't say how many tokens it used, so the cost can't be worked out")
                spent += (record["input_tokens"] * args.usd_in + record["output_tokens"] * args.usd_out) / 1e6
                records.append(record)
                if kept:
                    with kept.open("a", encoding="utf-8") as file:
                        file.write(json.dumps(record, ensure_ascii=False) + "\n")
            if per_minute and len(records) < len(test):
                time.sleep(max(0.0, args.at_once * 60 / per_minute - (time.monotonic() - began)))
    return {"task": args.task, "recipe_id": r.recipe_id, "model": args.model, "service": args.base_url, "shots": args.shots, "extra": json.loads(args.extra),
            "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "rows": len(records), "passed": sum(x["passed"] for x in records),
            "cut_off": sum(x["finish"] == "length" for x in records), "rows_also_in_training": overlap,
            "usd_per_million": {"input": args.usd_in, "output": args.usd_out}, "usd_total": round(spent, 6),
            "usd_per_1000_rows": round(spent / len(records) * 1000, 6), "records": records}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--task", required=True, choices=TASKS)
    parser.add_argument("--model", required=True)
    parser.add_argument("--base-url", default="https://openrouter.ai/api/v1")
    parser.add_argument("--shots", type=int, default=0)
    parser.add_argument("--usd-in", type=float, required=True, help="price of a million input tokens")
    parser.add_argument("--usd-out", type=float, required=True, help="price of a million output tokens")
    parser.add_argument("--max-usd", type=float, default=1.0)
    parser.add_argument("--at-once", type=int, default=4)
    parser.add_argument("--limit", type=int, help="only the first rows, for a trial")
    parser.add_argument("--extra", default="{}", help="more request fields as JSON, such as switching a model's thinking off")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    key = os.environ.get("E1_API_KEY", "")
    if not key:
        parser.error("set E1_API_KEY in the environment")
    if args.out.exists():
        parser.error(f"{args.out} is there already; results are never overwritten")
    result = run(args, key)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{args.model}, {args.task}, {args.shots} shown: {result['passed']} of {result['rows']} passed, "
          f"${result['usd_per_1000_rows']:.4f} per 1,000 rows, {result['cut_off']} cut off")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
