#!/usr/bin/env python3
"""Self-contained Advent of Code CLI (Python 3.9+ stdlib only).

Designed for blind AI pair-programming:
- `fetch` downloads puzzle.md and input.txt silently (never prints puzzle text).
- `run` executes sample or real inputs with timing and optional expected-value checks.
- `submit` checks local submission cache/bounds before hitting AoC, prints only the
  verdict, and automatically refreshes puzzle.md when Part 1 succeeds.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent
DAYS_DIR = ROOT_DIR / "days"
DEFAULT_YEAR = 2026
DEFAULT_USER_AGENT = "github.com/AkaashKolachina/AOC2026 by AkaashKolachina"

SOLUTION_TEMPLATE = '''from __future__ import annotations

# Fill these in from the puzzle description to auto-verify `--sample` runs.
SAMPLE_EXPECTED_PART1 = None
SAMPLE_EXPECTED_PART2 = None


def parse(raw: str):
    """Parse raw input text into your chosen data structure."""
    return raw.strip().splitlines()


def part1(data):
    raise NotImplementedError("Part 1 not implemented yet")


def part2(data):
    raise NotImplementedError("Part 2 not implemented yet")
'''


def load_dotenv(dotenv_path: Path = ROOT_DIR / ".env") -> None:
    """Load key=value pairs from .env without overriding existing env vars."""
    if not dotenv_path.is_file():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)


def get_year(cli_year: Optional[int]) -> int:
    if cli_year is not None:
        return cli_year
    env_year = os.environ.get("AOC_YEAR", "").strip()
    if env_year.isdigit():
        return int(env_year)
    return DEFAULT_YEAR


def get_session() -> str:
    session = os.environ.get("AOC_SESSION", "").strip()
    if not session or session == "your_session_cookie_here":
        raise SystemExit(
            "Error: AOC_SESSION is not configured.\n"
            "Copy .env.example to .env and set AOC_SESSION to your adventofcode.com session cookie."
        )
    return session


def get_user_agent() -> str:
    return os.environ.get("AOC_USER_AGENT", DEFAULT_USER_AGENT).strip() or DEFAULT_USER_AGENT


def day_dir(day: int) -> Path:
    if not (1 <= day <= 25):
        raise SystemExit(f"Error: day must be between 1 and 25 (got {day}).")
    return DAYS_DIR / f"day{day:02d}"


def aoc_request(
    url: str,
    *,
    session: str,
    method: str = "GET",
    form_data: Optional[Dict[str, str]] = None,
) -> str:
    headers = {
        "Cookie": f"session={session}",
        "User-Agent": get_user_agent(),
    }
    data_bytes = None
    if form_data is not None:
        data_bytes = urllib.parse.urlencode(form_data).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        if exc.code == 400:
            raise SystemExit(
                f"HTTP 400 from {url}: check that AOC_SESSION in .env is valid and not expired."
            ) from None
        if exc.code == 404:
            raise SystemExit(
                f"HTTP 404 from {url}: puzzle may not be unlocked yet (unlocks midnight EST)."
            ) from None
        raise SystemExit(f"HTTP {exc.code} error fetching {url}: {exc.reason}") from None
    except urllib.error.URLError as exc:
        raise SystemExit(f"Network error contacting {url}: {exc.reason}") from None


class AocArticleMarkdownParser(HTMLParser):
    """Converts <article class='day-desc'> blocks from AoC HTML into clean Markdown."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.articles: List[str] = []
        self._in_article = False
        self._article_depth = 0
        self._buf: List[str] = []
        self._in_pre = False
        self._in_code = False
        self._in_h2 = False
        self._in_p = False
        self._in_em = False
        self._in_li = False
        self._link_href: Optional[str] = None
        self._link_text: List[str] = []

    def _emit(self, text: str) -> None:
        if self._link_href is not None:
            self._link_text.append(text)
        else:
            self._buf.append(text)

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        attr_map = dict(attrs)
        if tag == "article":
            classes = (attr_map.get("class") or "").split()
            if not self._in_article and "day-desc" in classes:
                self._in_article = True
                self._article_depth = 1
                self._buf = []
                return
            if self._in_article:
                self._article_depth += 1
                return

        if not self._in_article:
            return

        if tag == "h2":
            self._in_h2 = True
            self._emit("## ")
        elif tag == "p":
            self._in_p = True
            if self._buf and not "".join(self._buf).endswith("\n\n"):
                self._emit("\n")
        elif tag == "pre":
            self._in_pre = True
            self._emit("\n```\n")
        elif tag == "code":
            self._in_code = True
            if not self._in_pre:
                self._emit("`")
        elif tag == "em":
            self._in_em = True
            if not self._in_pre:
                self._emit("**")
        elif tag == "ul":
            self._emit("\n")
        elif tag == "li":
            self._in_li = True
            self._emit("- ")
        elif tag == "a":
            href = attr_map.get("href") or ""
            if href.startswith("/"):
                href = "https://adventofcode.com" + href
            self._link_href = href
            self._link_text = []

    def handle_endtag(self, tag: str) -> None:
        if not self._in_article:
            return

        if tag == "article":
            self._article_depth -= 1
            if self._article_depth == 0:
                self._in_article = False
                raw = "".join(self._buf).strip()
                cleaned = re.sub(r"\n{3,}", "\n\n", raw)
                self.articles.append(cleaned)
                self._buf = []
            return

        if tag == "h2":
            self._in_h2 = False
            self._emit("\n\n")
        elif tag == "p":
            self._in_p = False
            self._emit("\n\n")
        elif tag == "pre":
            self._in_pre = False
            if self._buf and not self._buf[-1].endswith("\n"):
                self._emit("\n")
            self._emit("```\n\n")
        elif tag == "code":
            if not self._in_pre:
                self._emit("`")
            self._in_code = False
        elif tag == "em":
            if not self._in_pre:
                self._emit("**")
            self._in_em = False
        elif tag == "ul":
            self._emit("\n")
        elif tag == "li":
            self._in_li = False
            self._emit("\n")
        elif tag == "a" and self._link_href is not None:
            label = "".join(self._link_text).strip() or self._link_href
            href = self._link_href
            self._link_href = None
            self._link_text = []
            self._emit(f"[{label}]({href})")

    def handle_data(self, data: str) -> None:
        if not self._in_article:
            return
        if self._in_pre:
            self._emit(data)
            return
        if not (self._in_p or self._in_h2 or self._in_li or self._in_code or self._in_em or self._link_href is not None):
            if not data.strip():
                return
        text = data.replace("\r", "")
        if not self._in_code:
            text = re.sub(r"\s+", " ", text)
        if self._in_h2:
            text = text.strip("- ")
        self._emit(text)


def extract_puzzle_markdown(html_text: str, year: int, day: int) -> Tuple[str, int]:
    parser = AocArticleMarkdownParser()
    parser.feed(html_text)
    if not parser.articles:
        raise SystemExit(
            f"Error: could not find puzzle description in response for {year} Day {day}."
        )
    header = f"# Advent of Code {year} — Day {day}\n\nSource: https://adventofcode.com/{year}/day/{day}\n\n"
    body = "\n\n---\n\n".join(parser.articles)
    return header + body + "\n", len(parser.articles)


class MainArticleTextParser(HTMLParser):
    """Extracts plain text from <main><article>...</article></main>."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._in_main = False
        self._in_article = False
        self._chunks: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag == "main":
            self._in_main = True
        elif self._in_main and tag == "article":
            self._in_article = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "article":
            self._in_article = False
        elif tag == "main":
            self._in_main = False

    def handle_data(self, data: str) -> None:
        if self._in_article:
            self._chunks.append(data)

    def text(self) -> str:
        return re.sub(r"\s+", " ", "".join(self._chunks)).strip()


def parse_submission_response(html_text: str) -> Dict[str, Any]:
    parser = MainArticleTextParser()
    parser.feed(html_text)
    message = parser.text()
    # Strip trailing "[Return to Day X]" navigation link text.
    message = re.sub(r"\[Return to Day \d+\]\s*$", "", message).strip()
    lower = message.lower()

    if "that's the right answer" in lower:
        status = "correct"
    elif "you don't seem to be solving the right level" in lower or "did you already complete it" in lower:
        status = "already_solved"
    elif "you gave an answer too recently" in lower:
        status = "rate_limited"
    elif "your answer is too low" in lower:
        status = "too_low"
    elif "your answer is too high" in lower:
        status = "too_high"
    elif "that's not the right answer" in lower:
        status = "wrong"
    else:
        status = "unknown"

    wait_match = re.search(r"you have ([^.]+) left to wait", lower)
    return {
        "status": status,
        "message": message or "(empty response from server)",
        "wait": wait_match.group(1) if wait_match else None,
    }


def _default_submissions() -> Dict[str, Any]:
    return {
        "1": {
            "solved": False,
            "answer": None,
            "wrong_answers": [],
            "low_bound": None,
            "high_bound": None,
            "history": [],
        },
        "2": {
            "solved": False,
            "answer": None,
            "wrong_answers": [],
            "low_bound": None,
            "high_bound": None,
            "history": [],
        },
    }


def load_submissions(ddir: Path) -> Dict[str, Any]:
    path = ddir / "submissions.json"
    if not path.is_file():
        return _default_submissions()
    data = json.loads(path.read_text(encoding="utf-8"))
    defaults = _default_submissions()
    for part_key in ("1", "2"):
        if part_key not in data:
            data[part_key] = defaults[part_key]
    return data


def save_submissions(ddir: Path, data: Dict[str, Any]) -> None:
    path = ddir / "submissions.json"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def try_parse_int(value: str) -> Optional[int]:
    try:
        return int(value.strip())
    except ValueError:
        return None


def check_local_submission_guards(part_state: Dict[str, Any], answer_str: str) -> Optional[str]:
    if part_state.get("solved"):
        return f"Part already marked solved locally (accepted answer: {part_state.get('answer')})."
    if answer_str in part_state.get("wrong_answers", []):
        return f"Blocked locally: '{answer_str}' was already submitted and rejected."
    num = try_parse_int(answer_str)
    if num is not None:
        low = part_state.get("low_bound")
        high = part_state.get("high_bound")
        if low is not None and num <= low:
            return f"Blocked locally: {num} <= known too-low bound ({low})."
        if high is not None and num >= high:
            return f"Blocked locally: {num} >= known too-high bound ({high})."
    return None


def scaffold_day(day: int) -> Path:
    ddir = day_dir(day)
    ddir.mkdir(parents=True, exist_ok=True)
    sol_path = ddir / "solution.py"
    sample_path = ddir / "sample.txt"
    created = []
    if not sol_path.exists():
        sol_path.write_text(SOLUTION_TEMPLATE, encoding="utf-8")
        created.append(sol_path.relative_to(ROOT_DIR))
    if not sample_path.exists():
        sample_path.write_text("", encoding="utf-8")
        created.append(sample_path.relative_to(ROOT_DIR))
    if created:
        print("Created:", ", ".join(str(p) for p in created))
    else:
        print(f"Directory already scaffolded: {ddir.relative_to(ROOT_DIR)}")
    return ddir


def fetch_puzzle_file(day: int, year: int, session: str, ddir: Path, *, force: bool = False) -> int:
    puzzle_path = ddir / "puzzle.md"
    if puzzle_path.is_file() and puzzle_path.stat().st_size > 0 and not force:
        content = puzzle_path.read_text(encoding="utf-8")
        parts = 2 if "\n---\n" in content else 1
        print(
            f"Cached puzzle spec: {puzzle_path.relative_to(ROOT_DIR)} "
            f"(Parts available: {parts}) [hidden from agent]"
        )
        return parts

    url = f"https://adventofcode.com/{year}/day/{day}"
    html_text = aoc_request(url, session=session)
    markdown, parts = extract_puzzle_markdown(html_text, year, day)
    puzzle_path.write_text(markdown, encoding="utf-8")
    # IMPORTANT: Never print puzzle content to stdout (keeps agent blind).
    print(
        f"Saved puzzle spec: {puzzle_path.relative_to(ROOT_DIR)} "
        f"(Parts available: {parts}) [hidden from agent]"
    )
    return parts


def fetch_input_file(day: int, year: int, session: str, ddir: Path, *, force: bool = False) -> None:
    input_path = ddir / "input.txt"
    if input_path.is_file() and input_path.stat().st_size > 0 and not force:
        raw = input_path.read_text(encoding="utf-8")
        lines = len(raw.splitlines())
        print(
            f"Cached input: {input_path.relative_to(ROOT_DIR)} "
            f"({lines} lines, {len(raw.encode('utf-8'))} bytes)"
        )
        return

    url = f"https://adventofcode.com/{year}/day/{day}/input"
    raw = aoc_request(url, session=session)
    input_path.write_text(raw, encoding="utf-8")
    lines = len(raw.splitlines())
    print(
        f"Saved input: {input_path.relative_to(ROOT_DIR)} "
        f"({lines} lines, {len(raw.encode('utf-8'))} bytes)"
    )


def load_solution_module(ddir: Path):
    sol_path = ddir / "solution.py"
    if not sol_path.is_file():
        raise SystemExit(
            f"Error: {sol_path.relative_to(ROOT_DIR)} does not exist. "
            f"Run `python3 aoc.py fetch <day>` or `python3 aoc.py scaffold <day>` first."
        )
    spec = importlib.util.spec_from_file_location(f"aoc_{ddir.name}_solution", sol_path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"Error: failed to load {sol_path}")
    module = importlib.util.module_from_spec(spec)
    # Allow relative helper imports inside the day directory if desired.
    day_str = str(ddir)
    if day_str not in sys.path:
        sys.path.insert(0, day_str)
    spec.loader.exec_module(module)
    return module


def format_duration(seconds: float) -> str:
    if seconds < 1e-3:
        return f"{seconds * 1e6:.1f} µs"
    if seconds < 1.0:
        return f"{seconds * 1e3:.2f} ms"
    return f"{seconds:.3f} s"


def resolve_input_path(ddir: Path, part: int, *, sample: bool, custom_input: Optional[str]) -> Path:
    if custom_input:
        p = Path(custom_input)
        if not p.is_file():
            raise SystemExit(f"Error: input file not found: {p}")
        return p
    if sample:
        sample2 = ddir / "sample2.txt"
        if part == 2 and sample2.is_file() and sample2.stat().st_size > 0:
            return sample2
        sample1 = ddir / "sample.txt"
        if not sample1.is_file() or sample1.stat().st_size == 0:
            raise SystemExit(
                f"Error: {sample1.relative_to(ROOT_DIR)} is empty or missing. "
                "Paste the sample input there first."
            )
        return sample1
    real_input = ddir / "input.txt"
    if not real_input.is_file() or real_input.stat().st_size == 0:
        raise SystemExit(
            f"Error: {real_input.relative_to(ROOT_DIR)} is missing. "
            "Run `python3 aoc.py fetch <day>` first."
        )
    return real_input


def execute_part(
    module: Any,
    ddir: Path,
    part: int,
    *,
    sample: bool,
    custom_input: Optional[str],
) -> Tuple[Optional[Any], float, Optional[str]]:
    input_path = resolve_input_path(ddir, part, sample=sample, custom_input=custom_input)
    raw = input_path.read_text(encoding="utf-8")

    t0 = time.perf_counter()
    parsed = module.parse(raw) if hasattr(module, "parse") else raw
    fn_name = f"part{part}"
    if not hasattr(module, fn_name):
        raise SystemExit(f"Error: {ddir.name}/solution.py is missing `{fn_name}(data)`.")
    try:
        result = getattr(module, fn_name)(parsed)
    except NotImplementedError:
        return None, 0.0, "not_implemented"
    elapsed = time.perf_counter() - t0
    return result, elapsed, None


def cmd_scaffold(args: argparse.Namespace) -> None:
    scaffold_day(args.day)


def cmd_fetch(args: argparse.Namespace) -> None:
    year = get_year(args.year)
    session = get_session()
    ddir = scaffold_day(args.day)
    fetch_puzzle_file(args.day, year, session, ddir, force=args.force or args.refresh)
    fetch_input_file(args.day, year, session, ddir, force=args.force)


def cmd_run(args: argparse.Namespace) -> None:
    ddir = day_dir(args.day)
    module = load_solution_module(ddir)
    parts = [1, 2] if args.part == "both" else [int(args.part)]
    submissions = load_submissions(ddir) if not args.sample and not args.input else None
    mode_label = "sample" if args.sample else (args.input or "input")
    print(f"=== Day {args.day:02d} ({mode_label}) ===")

    any_failed = False
    for part in parts:
        try:
            result, elapsed, status = execute_part(
                module, ddir, part, sample=args.sample, custom_input=args.input
            )
        except Exception:
            print(f"Part {part}: ERROR")
            traceback.print_exc()
            any_failed = True
            continue

        if status == "not_implemented":
            print(f"Part {part}: [not implemented]")
            continue

        line = f"Part {part}: {result}  ({format_duration(elapsed)})"
        if args.sample:
            expected_attr = f"SAMPLE_EXPECTED_PART{part}"
            expected = getattr(module, expected_attr, None)
            if expected is not None:
                if str(result) == str(expected):
                    line += f"  [PASS == {expected}]"
                else:
                    line += f"  [FAIL: expected {expected}]"
                    any_failed = True
        elif submissions is not None and result is not None:
            part_state = submissions[str(part)]
            if part_state.get("solved") and str(result) == str(part_state.get("answer")):
                line += "  [matches accepted answer]"
            else:
                guard_msg = check_local_submission_guards(part_state, str(result))
                if guard_msg and not part_state.get("solved"):
                    line += f"  [WARNING: {guard_msg}]"
        print(line)

    if any_failed:
        sys.exit(1)


def cmd_submit(args: argparse.Namespace) -> None:
    year = get_year(args.year)
    session = get_session()
    ddir = day_dir(args.day)
    part = args.part

    if args.answer is not None:
        answer_str = str(args.answer).strip()
        elapsed_note = "manual answer"
    else:
        module = load_solution_module(ddir)
        result, elapsed, status = execute_part(
            module, ddir, part, sample=False, custom_input=None
        )
        if status == "not_implemented" or result is None:
            raise SystemExit(f"Error: Part {part} returned no answer ({status or 'None'}).")
        answer_str = str(result).strip()
        elapsed_note = format_duration(elapsed)

    submissions = load_submissions(ddir)
    part_state = submissions[str(part)]

    if not args.force:
        guard_msg = check_local_submission_guards(part_state, answer_str)
        if guard_msg:
            raise SystemExit(f"Submission skipped — {guard_msg} (use --force to override)")

    print(f"Submitting Day {args.day:02d} Part {part}: {answer_str} ({elapsed_note})...")
    url = f"https://adventofcode.com/{year}/day/{day_str_int(args.day)}/answer"
    html_text = aoc_request(
        url,
        session=session,
        method="POST",
        form_data={"level": str(part), "answer": answer_str},
    )
    verdict = parse_submission_response(html_text)
    status = verdict["status"]
    print(f"Verdict [{status.upper()}]: {verdict['message']}")

    part_state["history"].append(
        {
            "answer": answer_str,
            "status": status,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
    )

    num = try_parse_int(answer_str)
    if status == "correct":
        part_state["solved"] = True
        part_state["answer"] = answer_str
    elif status in ("wrong", "too_low", "too_high"):
        if answer_str not in part_state["wrong_answers"]:
            part_state["wrong_answers"].append(answer_str)
        if num is not None:
            if status == "too_low":
                prev = part_state.get("low_bound")
                part_state["low_bound"] = num if prev is None else max(prev, num)
            elif status == "too_high":
                prev = part_state.get("high_bound")
                part_state["high_bound"] = num if prev is None else min(prev, num)

    save_submissions(ddir, submissions)

    if status == "correct" and part == 1:
        print("Part 1 solved! Silently refreshing puzzle.md to unlock Part 2...")
        fetch_puzzle_file(args.day, year, session, ddir, force=True)


def day_str_int(day: int) -> str:
    return str(int(day))


def cmd_status(_args: argparse.Namespace) -> None:
    if not DAYS_DIR.is_dir():
        print("No days scaffolded yet. Run `python3 aoc.py fetch 1` to start.")
        return
    day_dirs = sorted(p for p in DAYS_DIR.iterdir() if p.is_dir() and re.match(r"^day\d{2}$", p.name))
    if not day_dirs:
        print("No days scaffolded yet. Run `python3 aoc.py fetch 1` to start.")
        return

    print(f"{'Day':<7} {'Puzzle':<8} {'Input':<7} {'Part 1':<12} {'Part 2':<12}")
    print("-" * 50)
    for ddir in day_dirs:
        has_puzzle = "yes" if (ddir / "puzzle.md").is_file() else "-"
        has_input = "yes" if (ddir / "input.txt").is_file() else "-"
        subs = load_submissions(ddir)
        p1 = "SOLVED" if subs["1"]["solved"] else (f"{len(subs['1']['wrong_answers'])} tries" if subs["1"]["wrong_answers"] else "-")
        p2 = "SOLVED" if subs["2"]["solved"] else (f"{len(subs['2']['wrong_answers'])} tries" if subs["2"]["wrong_answers"] else "-")
        print(f"{ddir.name:<7} {has_puzzle:<8} {has_input:<7} {p1:<12} {p2:<12}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aoc.py",
        description="Self-contained Advent of Code CLI for blind AI pair-programming.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_scaffold = sub.add_parser("scaffold", help="Create day directory and template files (offline).")
    p_scaffold.add_argument("day", type=int, help="Day number (1-25)")
    p_scaffold.set_defaults(func=cmd_scaffold)

    p_fetch = sub.add_parser("fetch", help="Scaffold a day and silently fetch puzzle.md + input.txt.")
    p_fetch.add_argument("day", type=int, help="Day number (1-25)")
    p_fetch.add_argument("--year", type=int, default=None, help="AoC year (default: AOC_YEAR or 2026)")
    p_fetch.add_argument("--refresh", action="store_true", help="Re-fetch puzzle.md (e.g., to pull Part 2)")
    p_fetch.add_argument("--force", action="store_true", help="Re-fetch both puzzle.md and input.txt")
    p_fetch.set_defaults(func=cmd_fetch)

    p_run = sub.add_parser("run", help="Run a day's solution on sample or real input.")
    p_run.add_argument("day", type=int, help="Day number (1-25)")
    p_run.add_argument("--part", choices=["1", "2", "both"], default="both", help="Which part to run")
    p_run.add_argument("--sample", action="store_true", help="Run against sample.txt (and sample2.txt if present)")
    p_run.add_argument("--input", type=str, default=None, help="Run against a custom input file path")
    p_run.set_defaults(func=cmd_run)

    p_submit = sub.add_parser("submit", help="Submit an answer for a day and part.")
    p_submit.add_argument("day", type=int, help="Day number (1-25)")
    p_submit.add_argument("part", type=int, choices=[1, 2], help="Part number (1 or 2)")
    p_submit.add_argument("--year", type=int, default=None, help="AoC year (default: AOC_YEAR or 2026)")
    p_submit.add_argument("--answer", type=str, default=None, help="Explicit answer (otherwise runs solution.py)")
    p_submit.add_argument("--force", action="store_true", help="Bypass local duplicate/bound checks")
    p_submit.set_defaults(func=cmd_submit)

    p_status = sub.add_parser("status", help="Show progress across scaffolded days.")
    p_status.set_defaults(func=cmd_status)

    return parser


def main(argv: Optional[List[str]] = None) -> None:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
