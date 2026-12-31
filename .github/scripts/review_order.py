"""Team review first, then Piyush. Run by review-order.yml in every repo when a pull request opens or gets a review.

CODEOWNERS makes GitHub ask Piyush as soon as a pull request opens. This takes that request back and asks the team that owns the repo.
When a teammate has approved, and no teammate is waiting for changes, it asks Piyush. It only moves review requests: the approvals a merge
needs (one teammate and Piyush) are enforced by branch protection, so nothing can be merged early if this fails to run.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

FINAL = "piyushgargog"
# Who reviews first, per repo: the team lead, then the backup. Nobody reviews their own work. The teams are in ekido-internal
# (since 31 Dec 2026). Piyush alone owns models and takumi (no team step there); network is Vaibhav's, apps and infra Prateek's.
V, P = "vaibhavparmarog", "PrateekSharma8800"
REVIEWERS = {
    "tasuki": [],                 # models: Piyush alone
    "takumi": [],                 # takumi: Piyush alone
    "ekido-core": [V, P],         # network
    "ekido-workers": [V, P],
    "ekido-coordinator": [V, P],
    "ekido-platform": [V, P],
    "ekido-contracts": [V, P],
    "ekido-inference": [V, P],
    "ekido-web": [P, V],          # apps
    "ekido-devices": [P, V],
    "ekido-infra": [P, V],        # infra
}


def plan(repo: str, author: str, reviews: list[dict], requested: list[str]) -> tuple[list[str], list[str]]:
    """Which review requests to add and which to remove. `reviews` is GitHub's list, oldest first."""
    team = [login for login in REVIEWERS[repo] if login != author]
    if not REVIEWERS[repo]:  # no team step: ask Piyush at once, unless it's his own pull request
        if author == FINAL or FINAL in requested or any(r["user"]["login"] == FINAL and r["state"] == "APPROVED" for r in reviews):
            return [], []
        return [FINAL], []
    latest = {}
    for review in reviews:
        if review["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):  # a comment doesn't change a decision
            latest[review["user"]["login"]] = review["state"]
    states = [latest.get(login) for login in team]
    if "APPROVED" in states and "CHANGES_REQUESTED" not in states:
        return ([] if FINAL in requested or latest.get(FINAL) == "APPROVED" else [FINAL]), []
    ask = [login for login in team if login not in requested and latest.get(login) in (None, "DISMISSED")]
    return ask, [FINAL] if FINAL in requested else []


def gh(*args: str, body: dict | None = None):
    done = subprocess.run(["gh", "api", *args, *(["--input", "-"] if body is not None else [])], text=True, capture_output=True,
                          input=json.dumps(body) if body is not None else None, check=False)
    if done.returncode:
        raise SystemExit(f"::error::GitHub refused {' '.join(args[:3])}: {done.stderr.strip()}")
    return json.loads(done.stdout)


def main() -> int:
    owner, repo = os.environ["REPO"].split("/")
    pull = f"repos/{owner}/{repo}/pulls/{int(os.environ['PR'])}"
    details = gh(pull)
    if details["draft"] or details["user"]["login"] == FINAL or details["user"]["type"] == "Bot":
        print("nothing to do: a draft, a bot or the project lead's own pull request")
        return 0
    reviews = [review for page in gh(f"{pull}/reviews?per_page=100", "--paginate", "--slurp") for review in page if review["user"]]
    add, remove = plan(repo, details["user"]["login"], reviews, [user["login"] for user in details["requested_reviewers"]])
    if remove:
        gh("-X", "DELETE", f"{pull}/requested_reviewers", body={"reviewers": remove})
    if add:
        gh("-X", "POST", f"{pull}/requested_reviewers", body={"reviewers": add})
    print(f"asked: {', '.join(add) or 'nobody new'}; taken back: {', '.join(remove) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
