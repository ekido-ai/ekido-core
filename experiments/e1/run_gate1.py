"""Run all of gate 1 with one key: every model below, the three tasks, with and without examples, then the table.

    python experiments/e1/run_gate1.py experiments/results/gate-1-api-20261230 --service gemini

`--service gemini` works on Google's free plan: slowly, and it goes on where it stopped when the day's free questions are used up. The cost it
prints is what the same questions would cost on the paid plan. `--service openrouter` needs a little credit and asks four makers' models.
It asks for the key without showing it, or takes it from E1_API_KEY. Each model gets a three-row trial first; one that fails is named and skipped.
A file that is there already is not asked again, so a stopped run can go on. It stops for good once the runs have cost MAX_USD together.
All rows are our own made-up data; no customer's data is sent.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import subprocess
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
# Prices from https://aistudio.google.com/docs/pricing on 30 December 2026. They can't switch thinking off, only turn it down.
# gemini-2.5-flash-lite is cheaper, but Google no longer gives it to new accounts.
GEMINI = {
    "gemini-3.1-flash-lite": (0.25, 1.50, {"reasoning_effort": "minimal"}),
    "gemini-3.5-flash-lite": (0.30, 2.50, {"reasoning_effort": "minimal"}),
}
ORDER = ("products", "tickets", "reviews")  # a free plan may stop halfway through a day: first what matters most to our customers
ASKED_BY_HAND = ("reviews-sealed",)  # only after the training run it belongs to: recipes/review-sentiment-more-hinglish
SERVICES = {  # name -> address, models, questions a minute (None: as fast as it goes)
    "openrouter": ("https://openrouter.ai/api/v1", MODELS, None),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", GEMINI, 12),
}


def settings(task: str, model: str, shots: int, base_url: str, limit: int | None, budget: float,
             per_minute: float | None = None, kept: Path | None = None) -> argparse.Namespace:
    usd_in, usd_out, extra = {**MODELS, **GEMINI}[model]
    return argparse.Namespace(task=task, model=model, shots=shots, base_url=base_url, usd_in=usd_in, usd_out=usd_out, max_usd=budget, at_once=1 if per_minute else 4,
                              per_minute=per_minute, kept=kept, limit=limit, extra=json.dumps(extra))


def run_all(folder: Path, key: str, base_url: str, models: dict = MODELS, per_minute: float | None = None) -> list[str]:
    folder.mkdir(parents=True, exist_ok=True)
    spent = sum(json.loads(path.read_text(encoding="utf-8"))["usd_total"] for path in folder.glob("*.json"))
    skipped = []
    for model in models:
        try:
            ask_api.run(settings("reviews", model, 0, base_url, 3, 0.05, per_minute), key)
            for task in ORDER:
                for shots in (0, 6):
                    path = folder / f"{task}-{model.replace('/', '-')}-{shots}.json"
                    if path.exists():
                        continue
                    if spent >= MAX_USD:
                        raise SystemExit(f"the runs have cost ${spent:.2f}, which is the limit")
                    result = ask_api.run(settings(task, model, shots, base_url, None, MAX_USD - spent, per_minute,
                                                  path.with_suffix(".part.jsonl")), key)
                    spent += result["usd_total"]
                    path.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                    path.with_suffix(".part.jsonl").unlink(missing_ok=True)
                    print(f"{model}, {task}, {shots} shown: {result['passed']} of {result['rows']}, {result['cut_off']} cut off", flush=True)
        except SystemExit as error:
            skipped.append(f"{model}: {error}")
            print(f"skipped {skipped[-1]}", flush=True)
    print(f"cost of all saved runs: ${spent:.4f}\n")
    return skipped


def clipboard() -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard"], capture_output=True, text=True, timeout=20).stdout


def typed_key() -> str:
    """The key, typed or pasted. In a hidden prompt on Windows, Ctrl+V arrives as an invisible character (0x16), not as the text."""
    key = getpass.getpass("API key (it won't be shown): ")
    if "\x16" in key and os.name == "nt":
        key = clipboard()
    key = key.strip()
    if not key.isascii() or not key.isprintable() or " " in key:
        raise SystemExit("That isn't a key: copy the key alone, run this again, and paste it once.")
    return key


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--service", choices=SERVICES, default="gemini")
    parser.add_argument("--per-minute", type=float, help="questions a minute, if your plan allows more or fewer")
    args = parser.parse_args(argv)
    key = os.environ.get("E1_API_KEY") or typed_key()
    if not key:
        parser.error("no key")
    base_url, models, per_minute = SERVICES[args.service]
    skipped = run_all(args.folder, key, base_url, models, args.per_minute or per_minute)
    if any(" 429" in why for why in skipped):
        print("Not finished. The same command goes on from here; a free plan gets new questions every day.\n")
    if any(args.folder.glob("*.json")):
        gate1.main([str(args.folder)])
    return 1 if skipped else 0


if __name__ == "__main__":
    raise SystemExit(main())
