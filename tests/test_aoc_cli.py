from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import aoc  # noqa: E402

SAMPLE_HTML_PART1 = """
<html><body><main>
<article class="day-desc">
  <h2>--- Day 1: Secret Puzzle ---</h2>
  <p>Find the <em>magic</em> sum of <code>1 + 2</code> and see <a href="/2026/about">about</a>.</p>
  <pre><code>10
20
30</code></pre>
  <ul><li>First item</li><li>Second item</li></ul>
</article>
</main></body></html>
"""

SAMPLE_HTML_PART1_AND_2 = (
    SAMPLE_HTML_PART1.replace("</main>", "")
    + """
<article class="day-desc">
  <h2 id="part2">--- Part Two ---</h2>
  <p>Now multiply everything by <code>2</code>.</p>
</article>
</main></body></html>
"""
)


class TestAocCli(unittest.TestCase):
    def test_extract_puzzle_markdown_part1_and_part2(self) -> None:
        md1, parts1 = aoc.extract_puzzle_markdown(SAMPLE_HTML_PART1, 2026, 1)
        self.assertEqual(parts1, 1)
        self.assertIn("## Day 1: Secret Puzzle", md1)
        self.assertIn("**magic**", md1)
        self.assertIn("`1 + 2`", md1)
        self.assertIn("[about](https://adventofcode.com/2026/about)", md1)
        self.assertIn("```\n10\n20\n30\n```", md1)
        self.assertIn("- First item", md1)

        md2, parts2 = aoc.extract_puzzle_markdown(SAMPLE_HTML_PART1_AND_2, 2026, 1)
        self.assertEqual(parts2, 2)
        self.assertIn("## Part Two", md2)

    def test_parse_submission_response_variants(self) -> None:
        cases = [
            ("<main><article><p>That's the right answer! You are one gold star closer. [Return to Day 1]</p></article></main>", "correct", None),
            ("<main><article><p>That's not the right answer; your answer is too low. [Return to Day 1]</p></article></main>", "too_low", None),
            ("<main><article><p>That's not the right answer; your answer is too high.</p></article></main>", "too_high", None),
            ("<main><article><p>That's not the right answer. Wait one minute.</p></article></main>", "wrong", None),
            ("<main><article><p>You gave an answer too recently; you have 42s left to wait.</p></article></main>", "rate_limited", "42s"),
            ("<main><article><p>You don't seem to be solving the right level. Did you already complete it?</p></article></main>", "already_solved", None),
        ]
        for html_text, expected_status, expected_wait in cases:
            res = aoc.parse_submission_response(html_text)
            self.assertEqual(res["status"], expected_status)
            self.assertEqual(res["wait"], expected_wait)
            self.assertNotIn("[Return to Day 1]", res["message"])

    def test_local_submission_guards(self) -> None:
        state = {
            "solved": False,
            "answer": None,
            "wrong_answers": ["100"],
            "low_bound": 50,
            "high_bound": 200,
        }
        self.assertIsNotNone(aoc.check_local_submission_guards(state, "100"))
        self.assertIsNotNone(aoc.check_local_submission_guards(state, "40"))
        self.assertIsNotNone(aoc.check_local_submission_guards(state, "50"))
        self.assertIsNotNone(aoc.check_local_submission_guards(state, "200"))
        self.assertIsNotNone(aoc.check_local_submission_guards(state, "250"))
        self.assertIsNone(aoc.check_local_submission_guards(state, "125"))

        state["solved"] = True
        state["answer"] = "125"
        self.assertIsNotNone(aoc.check_local_submission_guards(state, "126"))

    def test_blind_fetch_run_and_submit_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            tmp_days = tmp_root / "days"

            with mock.patch.object(aoc, "ROOT_DIR", tmp_root), \
                 mock.patch.object(aoc, "DAYS_DIR", tmp_days), \
                 mock.patch.dict("os.environ", {"AOC_SESSION": "fake-cookie", "AOC_YEAR": "2026"}, clear=False):

                def fake_request(url: str, *, session: str, method: str = "GET", form_data=None) -> str:
                    if url.endswith("/day/1") and method == "GET":
                        # Return Part 2 after Part 1 is solved
                        subs_path = tmp_days / "day01" / "submissions.json"
                        if subs_path.is_file() and json.loads(subs_path.read_text())["1"]["solved"]:
                            return SAMPLE_HTML_PART1_AND_2
                        return SAMPLE_HTML_PART1
                    if url.endswith("/day/1/input"):
                        return "10\n20\n30\n"
                    if url.endswith("/day/1/answer") and method == "POST":
                        ans = form_data["answer"]
                        if ans == "50":
                            return "<main><article><p>That's not the right answer; your answer is too low.</p></article></main>"
                        if ans == "60":
                            return "<main><article><p>That's the right answer! [Return to Day 1]</p></article></main>"
                        return "<main><article><p>That's not the right answer.</p></article></main>"
                    raise AssertionError(f"Unexpected request: {method} {url}")

                with mock.patch.object(aoc, "aoc_request", side_effect=fake_request):
                    # 1. Fetch must NOT leak puzzle text to stdout
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        aoc.main(["fetch", "1"])
                    out = buf.getvalue()
                    self.assertIn("hidden from agent", out)
                    self.assertNotIn("Secret Puzzle", out)
                    self.assertNotIn("magic", out)
                    self.assertTrue((tmp_days / "day01" / "puzzle.md").is_file())
                    self.assertTrue((tmp_days / "day01" / "input.txt").is_file())

                    # 2. Write a sample & solution and test `run --sample`
                    (tmp_days / "day01" / "sample.txt").write_text("1\n2\n3\n", encoding="utf-8")
                    (tmp_days / "day01" / "sample2.txt").write_text("2\n4\n", encoding="utf-8")
                    (tmp_days / "day01" / "solution.py").write_text(
                        "SAMPLE_EXPECTED_PART1 = 6\n"
                        "SAMPLE_EXPECTED_PART2 = 12\n"
                        "def parse(raw): return [int(x) for x in raw.strip().splitlines()]\n"
                        "def part1(data): return sum(data)\n"
                        "def part2(data): return sum(data) * 2\n",
                        encoding="utf-8",
                    )

                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        aoc.main(["run", "1", "--sample"])
                    run_out = buf.getvalue()
                    self.assertIn("Part 1: 6", run_out)
                    self.assertIn("[PASS == 6]", run_out)
                    self.assertIn("Part 2: 12", run_out)
                    self.assertIn("[PASS == 12]", run_out)

                    # 3. Submit a too-low manual answer, then verify local guard blocks <= 50
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        aoc.main(["submit", "1", "1", "--answer", "50"])
                    self.assertIn("TOO_LOW", buf.getvalue())

                    with self.assertRaises(SystemExit) as ctx:
                        aoc.main(["submit", "1", "1", "--answer", "40"])
                    self.assertIn("known too-low bound", str(ctx.exception))

                    # 4. Submit computed Part 1 answer (60) -> accepted + Part 2 refreshed blindly
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        aoc.main(["submit", "1", "1"])
                    submit_out = buf.getvalue()
                    self.assertIn("CORRECT", submit_out)
                    self.assertIn("Parts available: 2", submit_out)
                    self.assertNotIn("multiply everything", submit_out)
                    self.assertIn("Part Two", (tmp_days / "day01" / "puzzle.md").read_text(encoding="utf-8"))

                    # 5. Status shows SOLVED for Part 1
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        aoc.main(["status"])
                    self.assertIn("SOLVED", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
