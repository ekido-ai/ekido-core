"""How many tokens a final check has to generate, per recipe (ekido-internal #183). Uses only the tokenizer: no model is loaded, so it
runs anywhere. It does NOT measure seconds; it gives the work a check must do, which divides by a measured tokens-per-second.

    python -I experiments/verifier/token_budget.py --out experiments/results/verifier/token-budget-<date>.json

A final check generates one answer per test example, one prompt at a time (ekido_runtime.llm.generate_answers), in up to three passes:
the candidate, the base model, and the previous checkpoint when there is one (verifier evaluate_checkpoint). Each pass is bounded by the
recipe's `max_answer_tokens` per example and ends earlier when the model writes its end-of-text token."""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "ekido_core"))
from ekido_core.job_spec import LLM_BASES  # noqa: E402
from ekido_core.recipes import RECIPES  # noqa: E402

PASSES = 3


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit(f"{args.out} exists; this script never overwrites a results file")
    from transformers import AutoTokenizer

    base = LLM_BASES[0]
    tokenizer = AutoTokenizer.from_pretrained(base)
    recipes = {}
    for recipe_id, r in RECIPES.items():
        path = ROOT / "experiments" / "recipes" / recipe_id / "test.csv"
        if not path.exists():
            continue
        rows = list(csv.DictReader(path.open(encoding="utf-8", newline="")))
        answers = [len(tokenizer(row[r.columns[1]], add_special_tokens=False)["input_ids"]) for row in rows]
        prompts = [len(tokenizer(r.prompt(row[r.columns[0]]), add_special_tokens=False)["input_ids"]) for row in rows]
        recipes[recipe_id] = {
            "test_rows": len(rows), "answer_tokens_mean": round(statistics.mean(answers), 1), "answer_tokens_max": max(answers),
            "max_answer_tokens_cap": r.max_answer_tokens, "answers_cut_by_cap": sum(a > r.max_answer_tokens for a in answers),
            "prompt_tokens_mean": round(statistics.mean(prompts)),
            "tokens_to_generate_per_pass_if_answers_end_correctly": round(sum(answers)),
            "tokens_to_generate_per_pass_if_a_model_never_stops": len(rows) * r.max_answer_tokens,
        }
        recipes[recipe_id]["tokens_per_final_check_range"] = [recipes[recipe_id]["tokens_to_generate_per_pass_if_answers_end_correctly"] * 2,
                                                              recipes[recipe_id]["tokens_to_generate_per_pass_if_a_model_never_stops"] * PASSES]
    document = {"what": "tokens a final check generates, from the tokenizer only; no seconds were measured", "base_model": base,
                "passes_per_final_check": f"2 to {PASSES}", "recipes": recipes, "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(document, indent=2), encoding="utf-8")
    print(json.dumps({k: v["tokens_per_final_check_range"] for k, v in recipes.items()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
