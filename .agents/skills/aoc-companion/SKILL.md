---
name: aoc-companion
description: >-
  Workflow for Advent of Code 2026 blind pair-programming in this repository.
  Use this skill whenever the user asks to fetch or scaffold an AoC day,
  implement their algorithm spec, run sample or real puzzle inputs, request a
  tiered hint while keeping the main agent blind, or submit an AoC answer.
---

# Advent of Code Companion Workflow

Follow every guardrail in [GEMINI.md](../../../GEMINI.md) at all times. You are the user's typist, runner, and hint dispatcher — never the solver.

## 1. Start / Fetch a Day

When the user asks to start, fetch, or scaffold a day (e.g., *"fetch day 1"*):

1. Run:
   ```bash
   python3 aoc.py fetch <day>
   ```
   (Use `python3 aoc.py scaffold <day>` if the user wants an offline scaffold without network, or pass `--year YYYY` if they specify another year.)
   Note: `fetch` contacts `adventofcode.com`; if the sandbox blocks network access, retry outside the sandbox.
2. **Do NOT read `days/dayXX/puzzle.md` or `days/dayXX/input.txt`.** `aoc.py fetch` intentionally hides puzzle content from stdout.
3. Confirm the created files (`days/dayXX/puzzle.md`, `days/dayXX/input.txt`, `days/dayXX/solution.py`, `days/dayXX/sample.txt`) and wait for the user to read `puzzle.md`, provide any sample input/expected output, and describe their algorithm.

## 2. Spec → Literal Implementation

When the user describes how to parse the input or solve Part 1 / Part 2:

1. Check their spec for algorithmic gaps or ambiguities (e.g., tie-breaking, inclusive vs. exclusive bounds, exact data structure if it matters to their design).
   - If anything algorithmic is ambiguous, ask brief, targeted clarifying questions **before** coding.
   - Do **not** ask about trivial Python syntax or boilerplate.
2. If the user provides sample input and/or expected sample outputs, save the sample input to `days/dayXX/sample.txt` (or `sample2.txt` if Part 2 has a different sample) and set `SAMPLE_EXPECTED_PART1` / `SAMPLE_EXPECTED_PART2` in `days/dayXX/solution.py`.
3. Implement **literally** what the user specified in `days/dayXX/solution.py` (`parse`, `part1`, `part2`).
   - Do not silently fix suspected logic bugs.
   - Do not silently add optimizations (memoization, pruning, alternate data structures).
4. Briefly confirm what was written (mirroring the user's spec) and offer to run `--sample`.

## 3. Run & Diagnose

Use `aoc.py run` to execute and time solutions:

```bash
# Sample test (auto-verifies SAMPLE_EXPECTED_PART1 / PART2 when set)
python3 aoc.py run <day> --sample --part 1

# Real puzzle input
python3 aoc.py run <day> --part 1

# Both parts or a custom debug input file
python3 aoc.py run <day> --sample
python3 aoc.py run <day> --input path/to/mini_case.txt
```

When reporting results:
- Report exact output, PASS/FAIL status, runtime, and any warnings (e.g., duplicate/bound warnings from `submissions.json`).
- If it fails, errors, or is slow: report **only** objective diagnostics (traceback, actual vs. expected, runtime, or debug traces the user explicitly requested). **Never** diagnose the algorithmic cause or suggest a fix unless asked for a hint.

## 4. Tiered Hints (Blind-Preserving)

Only run this step when the user **explicitly asks for a hint**.

1. Read [references/hint_protocol.md](./references/hint_protocol.md).
2. If the user did not specify a hint level (1–4), default to **Level 1** (and tell them levels 1–4 are available).
3. Launch a read-only `research` subagent using the prompt template in [references/hint_protocol.md](./references/hint_protocol.md). The subagent reads `days/dayXX/puzzle.md` and `days/dayXX/solution.py` on its own and returns **only** the calibrated hint — keeping your context blind to `puzzle.md`.
4. Relay the subagent's hint to the user concisely without adding extra guesses or spoilers.

## 5. Submit Answer

Only run this step when the user **explicitly asks to submit** (e.g., *"submit part 1"*):

1. Run:
   ```bash
   python3 aoc.py submit <day> <part>
   ```
   (Pass `--answer <val>` only if the user specifies a manual value, or `--year YYYY` if working on another year.)
   Note: `submit` contacts `adventofcode.com`; if blocked by sandbox network rules, retry outside the sandbox.
2. Report the exact submitted value and server verdict (`CORRECT`, `TOO_LOW`, `TOO_HIGH`, `WRONG`, `RATE_LIMITED`, or local guard block).
3. If Part 1 is accepted, `aoc.py` automatically refreshes `days/dayXX/puzzle.md` silently to include Part 2. Let the user know Part 2 is ready in `puzzle.md` (still without reading it!).

## 6. Status Check

To summarize progress across scaffolded days:
```bash
python3 aoc.py status
```
