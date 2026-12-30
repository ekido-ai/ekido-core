"""Gate 1's tools against a made-up service on this machine: nothing leaves it."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import threading
import unittest.mock
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "e1"))
import ask_api  # noqa: E402
import gate1  # noqa: E402
import run_gate1  # noqa: E402

KEY = "test-key-1234"


class Service(BaseHTTPRequestHandler):
    """Knows the right answer to every held-out row, and is wrong or broken where a test asks for it."""

    answers: dict = {}
    seen: list = []
    fail: dict = {}  # model -> HTTP status, for ever
    once: list = []  # statuses given first, one each

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).seen.append((self.headers["Authorization"], body))
        status = self.once.pop(0) if self.once else self.fail.get(body["model"], 200)
        reply = {"error": "no"} if status != 200 else {
            "model": body["model"], "choices": [{"message": {"content": self.answers[body["messages"][-1]["content"]]}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 10}}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class Gate1(unittest.TestCase):
    def setUp(self):
        Service.answers, Service.seen, Service.fail, Service.once = {}, [], {}, []
        for task, recipe_id in ask_api.TASKS.items():
            r = ask_api.recipe(recipe_id)
            for row in ask_api.rows(task)[1]:
                Service.answers[r.prompt(row[r.columns[0]])] = row[r.columns[1]]
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Service)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def ask(self, task="products", shots=0, limit=None, budget=1.0, model="qwen/qwen3.7-flash"):
        return ask_api.run(run_gate1.settings(task, model, shots, self.url, limit, budget), KEY)

    def quiet(self, *args):
        with redirect_stdout(io.StringIO()) as out:
            result = run_gate1.run_all(*args)
        return result, out.getvalue()

    def test_held_out_rows_are_never_shown_as_examples(self):
        for task, recipe_id in ask_api.TASKS.items():
            source = ask_api.recipe(recipe_id).columns[0]
            held = {row[source].strip() for row in ask_api.rows(task)[1]}
            self.assertFalse(held & {row[source].strip() for row in ask_api.examples(task, 6)}, task)
            self.assertFalse(held & {row[source].strip() for row in ask_api.rows(task)[0]}, task)

    def test_examples_cover_the_labels_and_stay_the_same(self):
        self.assertEqual({row["label"] for row in ask_api.examples("tickets", 6)}, set(ask_api.recipe("ticket-sorter-hinglish").labels))
        self.assertEqual(ask_api.examples("reviews", 6), ask_api.examples("reviews", 6))

    def test_a_run_scores_like_our_checkers_and_counts_the_cost(self):
        result = self.ask(shots=6)
        self.assertEqual((result["passed"], result["rows"], result["rows_also_in_training"]), (60, 60, 0))
        self.assertAlmostEqual(result["usd_per_1000_rows"], (100 * 0.03 + 10 * 0.13) / 1e6 * 1000)
        header, body = Service.seen[0]
        self.assertEqual(header, f"Bearer {KEY}")
        self.assertEqual((len(body["messages"]), body["temperature"], body["max_tokens"], body["reasoning"]), (13, 0, 128, {"enabled": False}))
        self.assertNotIn(KEY, json.dumps(result))

    def test_a_busy_service_is_asked_again_and_a_refusal_stops(self):
        Service.once = [429, 503]
        with unittest.mock.patch.object(ask_api.time, "sleep"):
            self.assertEqual(self.ask(limit=2)["rows"], 2)
        Service.fail = {"qwen/qwen3.7-flash": 401}
        with self.assertRaisesRegex(SystemExit, "401"):
            self.ask(limit=1)

    def test_a_free_plan_stops_for_the_day_and_goes_on_with_what_is_missing(self):
        model, path = "gemini-3.1-flash-lite", self.folder / "products-x-0.part.jsonl"

        def day():
            return ask_api.run(run_gate1.settings("products", model, 0, self.url, None, 1.0, 12, path), KEY)

        with unittest.mock.patch.object(ask_api.time, "sleep") as slept:
            with unittest.mock.patch.object(ask_api, "ask", side_effect=self.only(25)), self.assertRaisesRegex(SystemExit, "429"):
                day()
            self.assertEqual(len(ask_api.lines(path)), 25)
            self.assertGreater(slept.call_args_list[0].args[0], 4)  # 12 a minute is one every 5 seconds
            Service.seen.clear()
            result = day()
        self.assertEqual((len(Service.seen), result["rows"], result["passed"]), (35, 60, 60))
        self.assertAlmostEqual(result["usd_total"], round(60 * (100 * 0.25 + 10 * 1.50) / 1e6, 6))
        self.assertEqual((Service.seen[0][1]["reasoning_effort"], "reasoning" in Service.seen[0][1]), ("minimal", False))
        with self.assertRaisesRegex(SystemExit, "other answers"):
            ask_api.run(run_gate1.settings("tickets", model, 0, self.url, None, 1.0, 12, path), KEY)

    @staticmethod
    def only(count):
        real, left = ask_api.ask, iter(range(count))

        def ask(*args, **more):
            if next(left, None) is None:
                raise SystemExit("the service said 429: no more today")
            return real(*args, **more)
        return ask

    def test_a_free_plan_waits_long_enough_after_too_many_questions(self):
        Service.once = [429, 429]
        with unittest.mock.patch.object(ask_api.time, "sleep") as slept:
            ask_api.run(run_gate1.settings("products", "gemini-3.1-flash-lite", 0, self.url, 1, 1.0, 12), KEY)
        self.assertEqual([c.args[0] for c in slept.call_args_list], [20, 20])

    def test_thinking_that_shows_only_in_the_total_is_charged(self):
        self.assertEqual(ask_api.output_tokens({"prompt_tokens": 100, "completion_tokens": 5, "total_tokens": 160}), 60)
        self.assertEqual(ask_api.output_tokens({"prompt_tokens": 100, "completion_tokens": 5}), 5)
        self.assertIsNone(ask_api.output_tokens({}))

    def test_a_key_pasted_with_ctrl_v_is_read_from_the_clipboard(self):
        def typed(text, copied=""):
            with unittest.mock.patch.object(run_gate1.getpass, "getpass", return_value=text), \
                    unittest.mock.patch.object(run_gate1, "clipboard", return_value=copied), unittest.mock.patch.object(run_gate1.os, "name", "nt"):
                return run_gate1.typed_key()

        self.assertEqual(typed(f" {KEY} "), KEY)
        self.assertEqual(typed("\x16", f"{KEY}\r\n"), KEY)
        for wrong in ("two words", "a\nb", "\x01key"):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(SystemExit, "copy the key alone"):
                typed("\x16", wrong)

    def test_it_stops_when_the_money_is_used_up(self):
        with self.assertRaisesRegex(SystemExit, "past --max-usd"):
            self.ask(budget=0.00001)

    def test_everything_runs_once_and_a_broken_model_is_skipped(self):
        Service.fail = {"openai/gpt-6-luna": 404}
        skipped, _ = self.quiet(self.folder, KEY, self.url)
        self.assertEqual(len(skipped), 1)
        self.assertIn("gpt-6-luna", skipped[0])
        self.assertEqual(len(list(self.folder.glob("*.json"))), 18)
        Service.seen.clear()
        self.quiet(self.folder, KEY, self.url)
        self.assertEqual(len(Service.seen), 4 * 3)  # only the trials again: three rows for each model
        table = gate1.summary(self.folder)
        self.assertEqual({(x["task"], x["rows"], x["passed"]) for x in table}, {("reviews", 150, 150), ("tickets", 100, 100), ("products", 60, 60)})
        self.assertEqual({x["verdict"] for x in table}, {"clearly worse"})

    def test_the_order_leaves_no_task_out(self):
        self.assertEqual(sorted(run_gate1.ORDER + run_gate1.ASKED_BY_HAND), sorted(ask_api.TASKS))

    def test_a_short_run_does_not_count(self):
        (self.folder / "x.json").write_text(json.dumps(self.ask(limit=5)), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "not a full run"):
            gate1.summary(self.folder)

    def test_our_own_scores_come_from_the_saved_results(self):
        self.assertEqual({k: (v["untrained"], v["passed"], v["rows"]) for k, v in gate1.ours().items()},
                         {"reviews": (95, 129, 150), "tickets": (65, 81, 100), "products": (0, 46, 60)})

    def test_the_reading_needs_the_whole_range(self):
        self.assertEqual(gate1.verdict(0.05, -0.02, 0.12), "within 3 points or better")
        self.assertEqual(gate1.verdict(0.0, -0.1, 0.1), "close, not settled")
        self.assertEqual(gate1.verdict(-0.05, -0.1, 0.02), "behind, not settled")
        self.assertEqual(gate1.verdict(-0.2, -0.3, -0.1), "clearly worse")
        d, low, high = gate1.difference(56, 70, 48, 80)  # Newcombe 1998, table II, method 10: 0.0524 to 0.3339
        self.assertEqual([round(x, 4) for x in (d, low, high)], [0.2, 0.0524, 0.3339])


if __name__ == "__main__":
    unittest.main()
