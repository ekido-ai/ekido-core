"""The rules for a pull request: tested, with screenshots, then the team's review, then Piyush's."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".github" / "scripts"))
import pr_report  # noqa: E402
import review_order  # noqa: E402

PIYUSH, VAIBHAV, PRATEEK = "piyushgargog", "vaibhavparmarog", "PrateekSharma8800"


def review(login, state):
    return {"user": {"login": login}, "state": state}


class ReviewOrder(unittest.TestCase):
    def test_a_new_pull_request_goes_to_the_team_and_not_yet_to_piyush(self):
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, [], [PIYUSH]), ([PRATEEK], [PIYUSH]))

    def test_piyush_is_asked_once_a_teammate_approves(self):
        approved = [review(PRATEEK, "APPROVED")]
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, approved, []), ([PIYUSH], []))
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, approved, [PIYUSH]), ([], []))
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, [*approved, review(PIYUSH, "APPROVED")], []), ([], []))

    def test_a_comment_is_not_an_approval(self):
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, [review(PRATEEK, "COMMENTED")], [PRATEEK]), ([], []))

    def test_wanted_changes_keep_it_away_from_piyush(self):
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, [review(PRATEEK, "CHANGES_REQUESTED")], [PIYUSH]), ([], [PIYUSH]))
        # An approval from someone else doesn't outvote the teammate who asked for changes.
        both = [review(PIYUSH, "APPROVED"), review(VAIBHAV, "CHANGES_REQUESTED")]
        self.assertEqual(review_order.plan("ekido-workers", PRATEEK, both, []), ([], []))

    def test_the_last_decision_counts(self):
        fixed = [review(PRATEEK, "CHANGES_REQUESTED"), review(PRATEEK, "APPROVED"), review(PRATEEK, "COMMENTED")]
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, fixed, []), ([PIYUSH], []))
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, [review(PRATEEK, "DISMISSED")], []), ([PRATEEK], []))

    def test_piyush_alone_reviews_models_and_takumi(self):
        for repo in ("tasuki", "takumi"):
            self.assertEqual(review_order.plan(repo, VAIBHAV, [], []), ([PIYUSH], []))
            self.assertEqual(review_order.plan(repo, PRATEEK, [], [PIYUSH]), ([], []))
            self.assertEqual(review_order.plan(repo, PRATEEK, [review(PIYUSH, "APPROVED")], []), ([], []))
            self.assertEqual(review_order.plan(repo, PIYUSH, [], []), ([], []))

    def test_every_team_repo_has_a_reviewer_whoever_wrote_it(self):
        for repo in [r for r, team in review_order.REVIEWERS.items() if team]:
            for author in (VAIBHAV, PRATEEK, PIYUSH):
                add, _ = review_order.plan(repo, author, [], [])
                self.assertTrue(add, (repo, author))
                self.assertNotIn(author, add)
                self.assertNotIn(PIYUSH, add)


GOOD = """## What changed
Refunds that got stuck are finished now. ekido-ai/ekido-internal#11

## Tests
```
python -m unittest: Ran 6 tests, OK
```

## Debugging notes
None: it worked the first time.

## Measurements
None: no numbers claimed.

## AI review
Checked for double refunds.

## Screenshots
![tests](https://github.com/user-attachments/assets/abc)
"""


class Evidence(unittest.TestCase):
    def test_a_complete_report_passes(self):
        self.assertEqual(pr_report.problems(GOOD) + pr_report.evidence_problems(GOOD), [])

    def test_each_missing_proof_is_named(self):
        for old, new, word in (("ekido-ai/ekido-internal#11", "", "ticket"), ("```", "", "output"),
                               ("![tests](https://github.com/user-attachments/assets/abc)", "None: nothing visible", "picture")):
            found = pr_report.evidence_problems(GOOD.replace(old, new))
            self.assertEqual(len(found), 1, found)
            self.assertIn(word, found[0])

    def test_pictures_pasted_as_html_or_a_video_link_count(self):
        for shot in ('<img width="800" alt="x" src="https://github.com/user-attachments/assets/a">', "https://github.com/user-attachments/assets/b"):
            self.assertEqual(pr_report.evidence_problems(GOOD.replace("![tests](https://github.com/user-attachments/assets/abc)", shot)), [])

    def test_only_docs_and_upkeep_may_skip_the_proof(self):
        for title in ("docs: fix a link", "chore(deps): update", "ci!: new gate"):
            self.assertTrue(pr_report.is_light(title), title)
        for title in ("feat: plans page", "fix(web): login", "perf: faster", "documentation", ""):
            self.assertFalse(pr_report.is_light(title), title)


if __name__ == "__main__":
    unittest.main()
