from __future__ import annotations

# Fill these in from the puzzle description to auto-verify `--sample` runs.
SAMPLE_EXPECTED_PART1 = 30
SAMPLE_EXPECTED_PART2 = 55


def parse(raw: str):
    """Parse raw input text into your chosen data structure."""
    return "r" + raw.strip()


def part1(data):
    mapping = {"r": 0, "o": 1, "y": 2, "g": 3, "b": 4, "v": 5}
    total = 0
    for i in range(1, len(data)):
        a1 = mapping[data[i - 1]]
        a2 = mapping[data[i]]
        if a1 >= a2:
            delta = (a2 + 6) - a1
        else:
            delta = a2 - a1
        total += delta
    return total


def part2(data):
    order = {"r": 0, "v": 1, "b": 2, "g": 3, "y": 4, "o": 5}
    sorted_data = "".join(sorted(data, key=lambda c: order[c]))
    return part1(sorted_data)
