# Advent of Code 2026 — Blind AI Pair Setup

This repo is configured for doing **Advent of Code** with an AI coding agent acting strictly as your **typist, test runner, and on-demand Socratic hint giver** — without ever solving puzzles for you.

## How the workflow works

1. **Blind Mode (`GEMINI.md` / `AGENTS.md`):** The main coding agent is forbidden from reading `puzzle.md` (and `input.txt` unless you ask it to check formatting). You read the puzzle yourself and describe the algorithm you want implemented.
2. **Literal Spec-to-Code:** The agent implements *only* the exact algorithm, data structures, and edge-case rules you describe. It will ask clarifying questions when a spec has a gap rather than inventing logic or silently fixing bugs.
3. **Diagnostic-Only Debugging:** When tests fail or time out, the agent reports objective facts (actual vs. expected, tracebacks, timing, requested debug traces) without suggesting fixes.
4. **Isolated Tiered Hints (`.agents/skills/aoc-companion/`):** When you explicitly ask for a Level 1–4 hint, the agent delegates to a read-only subagent to inspect `puzzle.md` and return *only* the requested hint level — keeping the main coding agent blind.

---

## One-time setup

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Log in to [adventofcode.com](https://adventofcode.com), open browser DevTools → Application/Storage → Cookies, and copy the `session` cookie value into `.env` as `AOC_SESSION=...`.

> **Note:** `.env`, `days/*/input.txt`, `days/*/puzzle.md`, and `days/*/submissions.json` are all in `.gitignore` so credentials, copyrighted puzzle text, and personal inputs are never committed.

---

## CLI Usage (`aoc.py`)

Uses Python 3 standard library only (zero external dependencies).

```bash
# Scaffold a day and silently fetch puzzle.md + input.txt (does not print puzzle text)
python3 aoc.py fetch 1

# Scaffold a day locally without network (if you just want the template files)
python3 aoc.py scaffold 1

# Run against sample.txt (auto-checks SAMPLE_EXPECTED_PART1 / PART2 if set)
python3 aoc.py run 1 --sample
python3 aoc.py run 1 --sample --part 1

# Run against your real input.txt with timing
python3 aoc.py run 1
python3 aoc.py run 1 --part 2

# Submit computed answer for part 1 or 2 (caches wrong answers & bounds locally)
# Automatically refreshes puzzle.md with Part 2 when Part 1 is accepted!
python3 aoc.py submit 1 1

# Submit an explicit answer value
python3 aoc.py submit 1 1 --answer 42

# View progress across scaffolded days
python3 aoc.py status
```

You can also pass `--year 2025` (or set `AOC_YEAR` in `.env`) to test or practice on earlier years.

---

## Working with the Agent

- **"Fetch day 1"** — scaffolds `days/day01/` and downloads `puzzle.md` + `input.txt` without exposing the puzzle text to the agent.
- **Describe your algorithm** — tell the agent the sample input/expected answer (or put them in `days/day01/sample.txt` and `solution.py`) and describe your exact approach.
- **"Run sample" / "Run real input"** — runs `aoc.py run` and reports exact outputs + timings.
- **"Give me a level 1 hint"** (levels 1–4) — invokes an isolated subagent to inspect `puzzle.md` + your code and return a calibrated hint without spoiling the solve.
- **"Submit part 1"** — runs `aoc.py submit 1 1` and reports only the verdict (and silently unlocks Part 2 in `puzzle.md` on success).
