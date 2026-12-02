from __future__ import annotations

from collections import Counter

# Fill these in from the puzzle description to auto-verify `--sample` runs.
SAMPLE_EXPECTED_PART1 = 186276
SAMPLE_EXPECTED_PART2 = None


def parse(raw: str) -> list[int]:
    """Parse raw input text into your chosen data structure."""
    return [int(line) for line in raw.strip().splitlines()]


def part1(data: list[int]) -> int:
    counts = Counter(data)
    keys = sorted(counts.keys(), key=lambda k: counts[k], reverse=True)
    return keys[0] * keys[1] * keys[2]


def part2(data: list[int]) -> int:
    counts = Counter(data)
    keys = sorted(counts.keys(), key=lambda k: counts[k], reverse=False)
    return keys[0] * keys[1] * keys[2]
