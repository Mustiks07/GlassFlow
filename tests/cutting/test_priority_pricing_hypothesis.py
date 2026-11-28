"""Small exhaustive capacity oracle for the research-only H1 selection score."""

import importlib.util
from itertools import combinations
from pathlib import Path


def test_fractional_score_dominates_exhaustive_integer_capacity_choices():
    path = Path(__file__).resolve().parents[2] / "docs/experiments/next_cutting/compare.py"
    spec = importlib.util.spec_from_file_location("h1_capacity_research", path)
    research = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(research)
    items = [(16, 8.0), (25, 12.0), (36, 15.0), (49, -4.0)]
    for capacity in (0, 15, 16, 30, 41, 65, 200):
        exact = max(sum(v for _, v in group) for count in range(len(items) + 1)
                    for group in combinations(items, count) if sum(w for w, _ in group) <= capacity)
        assert research.fractional_profit_upper(items, capacity) + 1e-8 >= exact
