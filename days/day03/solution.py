from __future__ import annotations

from itertools import combinations

# Fill these in from the puzzle description to auto-verify `--sample` runs.
SAMPLE_EXPECTED_PART1 = 5
SAMPLE_EXPECTED_PART2 = 6


def parse(raw: str):
    """Parse raw input text into your chosen data structure."""
    return [list(line) for line in raw.strip().splitlines()]


def part1(data):
    height = len(data)
    width = len(data[0]) if height else 0
    max_len = min(width, height)

    trees = {
        (x, y)
        for y, row in enumerate(data)
        for x, cell in enumerate(row)
        if cell == "#"
    }

    num_squares = 0
    for x, y in trees:
        for l in range(1, max_len - x):
            if (x + l, y) in trees and (x, y + l) in trees and (x + l, y + l) in trees:
                num_squares += 1

    return num_squares


def part2(data):
    trees = {
        (x, y)
        for y, row in enumerate(data)
        for x, cell in enumerate(row)
        if cell == "#"
    }

    pairs = set(combinations(trees, 2))
    squares = set()
    for (x1, y1), (x2, y2) in pairs:
        dx = x2 - x1
        dy = y2 - y1
        rot_x, rot_y = dy, -dx
        c = (x1 + rot_x, y1 + rot_y)
        d = (x2 + rot_x, y2 + rot_y)
        if c in trees and d in trees:
            squares.add(tuple(sorted(((x1, y1), (x2, y2), c, d))))

    return len(squares)
