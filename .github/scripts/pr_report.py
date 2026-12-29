"""Fails a pull request whose description is missing a report section, or leaves one empty.

Reads the PR body from the PR_BODY environment variable (never interpolated into a shell command) and the author
from PR_AUTHOR. A change to how something works (feat, fix, perf, refactor in the title) must also link its ticket, paste the test output and
attach a screenshot. The title comes from the event file GitHub gives every run. Authors in EXEMPT skip the check: the project lead, whose PRs are reviewed differently, and bots.
"""

from __future__ import annotations

import json
import os
import re
import sys

SECTIONS = ["What changed", "Tests", "Debugging notes", "Measurements", "AI review", "Screenshots"]
EXEMPT = {"piyushgargog", "dependabot[bot]", "github-actions[bot]"}
MIN_CHARS = 12  # Enough for "None: <reason>", too little for an empty-looking placeholder.
PLACEHOLDERS = {"none", "n/a", "na", "-", "todo", "tbd", "same", "."}


LIGHT = ("docs", "chore", "ci", "test", "build", "revert")  # these may say "None: <reason>" for screenshots and test output
IMAGE = re.compile(r"!\[[^\]]*\]\(\s*https://\S+\)|<(?:img|video)\b[^>]*\bsrc=[\"']https://|https://github\.com/user-attachments/assets/\S+", re.I)
TICKET = re.compile(r"#\d+|https://github\.com/ekido-ai/[\w.-]+/issues/\d+")


def sections(body: str) -> dict[str, str]:
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)  # Template hints don't count as content.
    found: dict[str, str] = {}
    parts = re.split(r"^##\s+(.+?)\s*$", body, flags=re.M)
    for title, text in zip(parts[1::2], parts[2::2]):
        found[title.strip().lower()] = text.strip()
    return found


def evidence_problems(body: str) -> list[str]:
    found = sections(body or "")
    result = []
    if not TICKET.search(found.get("what changed", "")):
        result.append("'## What changed' has no ticket: link it, for example ekido-ai/ekido-internal#11")
    if "```" not in found.get("tests", ""):
        result.append("'## Tests' has no output: test before opening the pull request, and paste the commands and their output between ``` lines")
    if not IMAGE.search(found.get("screenshots", "")):
        result.append("'## Screenshots' has no picture: attach the change working, or the tests passing if nothing is visible")
    return result


def title_from_event() -> str:
    try:
        with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as file:
            return json.load(file)["pull_request"]["title"]
    except (KeyError, OSError, ValueError, TypeError):
        return ""


def is_light(title: str) -> bool:
    return bool(re.match(rf"({'|'.join(LIGHT)})(\([^)]*\))?!?:", title.strip()))


def problems(body: str) -> list[str]:
    found = sections(body or "")
    result = []
    for name in SECTIONS:
        text = found.get(name.lower())
        if text is None:
            result.append(f"missing section '## {name}'")
        elif len(text) < MIN_CHARS or text.lower().strip(" .:") in PLACEHOLDERS:
            result.append(f"section '## {name}' is empty or a placeholder; write the real content, or 'None: <reason>'")
    return result


def main() -> int:
    author = os.environ.get("PR_AUTHOR", "")
    if author in EXEMPT:
        print(f"{author} is exempt from the report check")
        return 0
    body = os.environ.get("PR_BODY", "")
    found = problems(body)
    if not is_light(title_from_event()):
        found += evidence_problems(body)
    for problem in found:
        print(f"::error::{problem}")
    if found:
        print("No report, no merge: fill in every section of the PR template (see the PR description).")
        return 1
    print("Report complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
