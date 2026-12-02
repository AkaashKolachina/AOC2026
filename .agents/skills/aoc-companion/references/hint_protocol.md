# Tiered Hint Protocol (Blind-Preserving Subagent)

When the user asks for a hint, **do NOT read `puzzle.md` yourself**. Instead, invoke a `research` subagent with the prompt template below so only the isolated subagent sees `puzzle.md`.

## Hint Levels

- **Level 1 — Nudge (default):**
  - Give **either** 1–2 short Socratic questions **or** a tiny synthetic counterexample input (not copied verbatim from `puzzle.md`) where the user's current `solution.py` produces a different result than the puzzle rules require.
  - Do NOT state what the bug is, do NOT name an algorithm, and do NOT suggest a fix.
- **Level 2 — Direction:**
  - Point to the specific rule/detail in the puzzle or the specific stage/assumption in `solution.py` that is misaligned or causing a bottleneck.
  - Still do NOT name the exact algorithm or give the fix.
- **Level 3 — Concept:**
  - Name the algorithmic concept, mathematical property, or data-structure family that resolves the issue (e.g., *"cycle detection"*, *"interval merging"*, *"BFS with state `(pos, dir)`"*, *"Chinese Remainder Theorem"*).
  - Do NOT write out the step-by-step wiring or code.
- **Level 4 — Concrete Approach:**
  - Give a concise step-by-step algorithmic plan to solve/fix the part, in plain English.
  - Still do NOT write drop-in Python code unless the user explicitly asked for code.

## Subagent Prompt Template

Invoke `research` with `Role: "AoC Hint Giver"` and a prompt filled in from this template:

```text
You are a strict Socratic Advent of Code hint-giver. The parent coding agent is intentionally blind to the puzzle description — your reply must NOT quote, summarize, or leak the puzzle statement so the parent agent stays blind.

Read these two files:
- <ABS_PATH>/days/dayXX/puzzle.md
- <ABS_PATH>/days/dayXX/solution.py

Context from the user:
- Target part: Part <1 or 2>
- Requested hint level: Level <1 | 2 | 3 | 4>
- User's question / symptom (if any): <USER_NOTE_OR_NONE>

Rules for your reply:
1. Strictly match ONLY the requested hint level definition:
   - Level 1 (Nudge): 1-2 short Socratic questions OR a tiny synthetic counterexample where solution.py disagrees with the puzzle rules. Zero mention of the fix or algorithm name.
   - Level 2 (Direction): Point to the exact assumption/rule or stage of solution.py that is mismatched or slow. Do not name the solution algorithm or write the fix.
   - Level 3 (Concept): Name the relevant algorithmic concept/data structure/invariant without detailing the implementation steps.
   - Level 4 (Concrete Approach): Give a concise plain-English algorithmic plan without writing Python code.
2. NEVER reveal the puzzle story, full rules, or final answer.
3. NEVER write Python solution code.
4. Keep your response concise (under 6 sentences) and clearly label it `Hint (Day XX Part P — Level L):`.
```
