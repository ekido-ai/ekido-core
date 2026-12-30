"""Run all of gate 1 with one key: every model below, the three tasks, with and without examples, then the table.

    python experiments/e1/run_gate1.py experiments/results/gate-1-api-20261230

It asks for the key without showing it, or takes it from E1_API_KEY. Each model gets a three-row trial first; one that fails is named and skipped.
A file that is there already is not asked again, so a stopped run can go on. It stops for good once the runs have cost MAX_USD together.
All rows are our own made-up data; no customer's data is sent.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ask_api  # noqa: E402
import gate1  # noqa: E402

MAX_USD = 2.0
OFF = {"reasoning": {"enabled": False}}  # short answers need no thinking, and thinking would only make the API slower and dearer
# Price of a million tokens in and out, and extra settings. From https://openrouter.ai/api/v1/models on 30 December 2026.
MODELS = {
    "qwen/qwen3.7-flash": (0.03, 0.13, OFF),
    "deepseek/deepseek-v4.1-flash": (0.05, 0.24, OFF),
    "openai/gpt-6-luna": (0.10, 0.50, OFF),
    "google/gemini-3.1-flash-lite": (0.25, 1.50, OFF),
}


def settings(task: str, model: str, shots: int, base_url: str, limit: int | None, budget: float) -> argparse.Namespace:
    usd_in, usd_out, extra = MODELS[model]
    return argparse.Namespace(task=task, model=model, shots=shots, base_url=base_url, usd_in=usd_in, usd_out=usd_out, max_usd=budget, at_once=4,
                              limit=limit, extra=json.dumps(extra))


def run_all(folder: Path, key: str, base_url: str) -> list[str]:
    folder.mkdir(parents=True, exist_ok=True)
    spent = sum(json.loads(path.read_text(encoding="utf-8"))["usd_total"] for path in folder.glob("*.json"))
    skipped = []
    for model in MODELS:
        try:
            ask_api.run(settings("reviews", model, 0, base_url, 3, 0.05), key)
            for task in ask_api.TASKS:
                for shots in (0, 6):
                    path = folder / f"{task}-{model.replace('/', '-')}-{shots}.json"
                    if path.exists():
                        continue
                    if spent >= MAX_USD:
                        raise SystemExit(f"the runs have cost ${spent:.2f}, which is the limit")
                    result = ask_api.run(settings(task, model, shots, base_url, None, MAX_USD - spent), key)
                    spent += result["usd_total"]
                    path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                    print(f"{model}, {task}, {shots} shown: {result['passed']} of {result['rows']}, {result['cut_off']} cut off", flush=True)
        except SystemExit as error:
            skipped.append(f"{model}: {error}")
            print(f"skipped {skipped[-1]}", flush=True)
    print(f"cost of all saved runs: ${spent:.4f}\n")
    return skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--base-url", default="https://openrouter.ai/api/v1")
    args = parser.parse_args(argv)
    key = os.environ.get("E1_API_KEY") or getpass.getpass("API key (it won't be shown): ").strip()
    if not key:
        parser.error("no key")
    skipped = run_all(args.folder, key, args.base_url)
    gate1.main([str(args.folder)])
    return 1 if skipped else 0


if __name__ == "__main__":
    raise SystemExit(main())
