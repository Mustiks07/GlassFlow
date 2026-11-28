"""Small positive controls distinguish operator capability from benchmark promotion."""
import importlib.util
import time
from pathlib import Path

from ortools.sat.python import cp_model

from glassflow.contracts.cutting import Placement, SolverConfig
from glassflow.modules.cutting.conversion import input_from_snapshot
from glassflow.modules.cutting.engine import CuttingEngine
from glassflow.modules.cutting.scenarios import canonical_candidate

from .conftest import make_snapshot

spec = importlib.util.spec_from_file_location("cutting_night_operators",
    Path(__file__).resolve().parents[2] / "docs/experiments/night_cutting_v3/operators.py")
operators = importlib.util.module_from_spec(spec)
spec.loader.exec_module(operators)
Study = operators.Study


def experiment(remnants, parts, placements, quota=0):
    data = input_from_snapshot(make_snapshot(remnants, parts), config=SolverConfig(
        profile="quick", time_limit_seconds=1, minimum_free_remnants=quota))
    template = CuttingEngine().solve(data)
    rows = [Placement(part_id=pid, remnant_id=placements[pid][0], x_mm=placements[pid][1], y_mm=placements[pid][2], rot=0)
            if pid in placements else Placement(part_id=pid, remnant_id="NEW") for pid in (p.part_id for p in data.parts)]
    baseline = canonical_candidate(data, template.model_copy(update={"placements": rows}))
    return Study(data, baseline)


def test_h01_proven_subset_cut_improves_all_new_but_unknown_cannot_cut(monkeypatch):
    inputs = ([("r", "clear-4", 50, 50, False)], [(p, "order", "clear-4", 24, 24, False) for p in ("a", "b")], {})
    study = experiment(*inputs)
    study.h01(time.monotonic() + 1)
    assert study.stats["proven_subset_cuts"] == 1
    assert study.best.metrics.covered_area_mm2 == 24 * 24
    assert study.stats["invalid_candidates"] == 0
    unknown = experiment(*inputs)
    solve = unknown.run_model
    monkeypatch.setattr(unknown, "run_model", lambda model, deadline, stage:
                        (None, cp_model.UNKNOWN) if stage == "h01_oracle" else solve(model, deadline, stage))
    unknown.h01(time.monotonic() + 1)
    assert unknown.stats["proven_subset_cuts"] == 0
    assert unknown.best.metrics.covered_area_mm2 == 0


def test_h02_moves_blocker_to_sheet_ineligible_for_target():
    inputs = ([("large", "clear-4", 90, 45, False), ("square", "clear-4", 45, 45, False)],
        [("target", "o", "clear-4", 80, 10, False), ("blocker", "o", "clear-4", 35, 35, False)],
        {"blocker": ("large", 5, 5)})
    control = experiment(*inputs)
    assert control.eligible["target"] == ["large"]
    control.h02(time.monotonic() + 1, hops=0)
    assert control.best.metrics.covered_area_mm2 == 1225
    for hints in (True, False):
        candidate = experiment(*inputs)
        candidate.h02(time.monotonic() + 1, hops=2, hints=hints)
        assert candidate.best.metrics.covered_area_mm2 == 2025
        assert candidate.rows()["blocker"].remnant_id == "square"
        assert candidate.best.metrics.fully_covered_orders == 1


def test_h03_pattern_deletion_combines_two_complete_witnesses():
    study = experiment([("r1", "clear-4", 55, 30, False), ("r2", "clear-4", 55, 30, False)],
        [(p, "o", "clear-4", 20, 20, False) for p in ("a", "b", "c")],
        {"a": ("r1", 5, 5), "b": ("r1", 28, 5)})
    second = study.best.model_copy(update={"placements": [Placement(part_id="a", remnant_id="NEW"),
        Placement(part_id="b", remnant_id="r2", x_mm=5, y_mm=5, rot=0),
        Placement(part_id="c", remnant_id="r2", x_mm=28, y_mm=5, rot=0)]})
    study.observe(second, "second")
    study.exchange(time.monotonic() + 1, deletion=False)
    assert study.best.metrics.covered_area_mm2 == 800
    study.exchange(time.monotonic() + 1, deletion=True)
    assert study.best.metrics.covered_area_mm2 == 1200 and study.best.metrics.fully_covered_orders == 1
    assert study.stats["invalid_candidates"] == 0


def test_h02_keeps_a_frontier_slot_if_target_fits_many_sheets():
    # Five long sheets are all occupied by equal square blockers. The sixth sheet
    # fits a square blocker only. Sorting all five targets into the window first
    # would erase the extra hop even with hops=2.
    stocks = [(f"r{i}", "clear-4", 90, 51, False) for i in range(5)]
    stocks += [("z-square", "clear-4", 51, 51, False)]
    demand = [(f"b{i}", "o", "clear-4", 41, 41, False) for i in range(5)]
    demand += [("target", "o", "clear-4", 80, 10, False)]
    layout = {f"b{i}": (f"r{i}", 5, 5) for i in range(5)}
    study = experiment(stocks, demand, layout)
    study.h02(time.monotonic() + 1, hops=2, max_pieces=5)
    assert study.best.metrics.covered_area_mm2 == 5 * 1681 + 800
    assert study.best.metrics.fully_covered_orders == 1


def test_exchange_rejects_geometrically_valid_donor_from_different_snapshot():
    inputs = ([("r", "clear-4", 25, 25, False), ("free", "mirror-4", 20, 20, False)],
        [("p", "o", "clear-4", 10, 10, False)], {})
    study = experiment(*inputs)
    changed = study.data.model_copy(deep=True)
    changed.reservation_state_sha256 = "different-versioned-owner"
    stale = CuttingEngine().solve(changed)
    assert canonical_candidate(study.data, stale) is not None
    assert not study.observe(stale, "foreign_owner")
    changed = study.data.model_copy(deep=True)
    changed.config.minimum_free_remnants = 1
    assert not study.observe(CuttingEngine().solve(changed), "foreign_quota")
    assert not study.pool and study.best.metrics.covered_area_mm2 == 0
