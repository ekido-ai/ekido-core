"""The rules for a pull request: tested, with screenshots, then the team's review, then Piyush's."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".github" / "scripts"))
import pr_report  # noqa: E402
import review_order  # noqa: E402

PIYUSH, VAIBHAV, ARVIND, PRATEEK = "piyushgargog", "vaibhavparmarog", "arvindkushwaha55", "PrateekSharma8800"


def review(login, state):
    return {"user": {"login": login}, "state": state}


class ReviewOrder(unittest.TestCase):
    def test_a_new_pull_request_goes_to_the_team_and_not_yet_to_piyush(self):
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, [], [PIYUSH]), ([ARVIND], [PIYUSH]))

    def test_piyush_is_asked_once_a_teammate_approves(self):
        approved = [review(ARVIND, "APPROVED")]
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, approved, []), ([PIYUSH], []))
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, approved, [PIYUSH]), ([], []))
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, [*approved, review(PIYUSH, "APPROVED")], []), ([], []))

    def test_a_comment_is_not_an_approval(self):
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, [review(ARVIND, "COMMENTED")], [ARVIND]), ([], []))

    def test_wanted_changes_keep_it_away_from_piyush(self):
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, [review(ARVIND, "CHANGES_REQUESTED")], [PIYUSH]), ([], [PIYUSH]))
        # Someone from another team opened it: one approval doesn't outvote the teammate who asked for changes.
        both = [review(ARVIND, "APPROVED"), review(VAIBHAV, "CHANGES_REQUESTED")]
        self.assertEqual(review_order.plan("ekido-workers", PRATEEK, both, []), ([], []))

    def test_the_last_decision_counts(self):
        fixed = [review(ARVIND, "CHANGES_REQUESTED"), review(ARVIND, "APPROVED"), review(ARVIND, "COMMENTED")]
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, fixed, []), ([PIYUSH], []))
        self.assertEqual(review_order.plan("ekido-workers", VAIBHAV, [review(ARVIND, "DISMISSED")], []), ([ARVIND], []))

    def test_every_repo_has_a_reviewer_whoever_wrote_it(self):
        for repo in review_order.REVIEWERS:
            for author in (VAIBHAV, ARVIND, PRATEEK):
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
