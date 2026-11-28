"""Adversarial development witnesses for H05. No released CSV, sealed data or mutable DB."""
import itertools
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "docs/experiments/night_quota_research"))
sys.path.insert(0, str(ROOT / "docs/experiments/night_cutting_v3"))
from worker import official_check  # noqa: E402 (also pins one CPU)

# isort: split
from projection import admissible_groups, capture, project, refit  # noqa: E402

from glassflow.contracts.cutting import CutMetrics, CutPlan, Placement, SolverConfig  # noqa: E402
from glassflow.modules.cutting.conversion import input_from_snapshot  # noqa: E402
from glassflow.modules.cutting.domain import MaterialSpec, PartSpec, RemnantSpec, Snapshot  # noqa: E402
from glassflow.modules.cutting.scenarios import canonical_candidate  # noqa: E402


def stock(rid, length=50, width=40, *, material="m", defect=False, original=True, status="available"):
    return RemnantSpec(rid, material, length, width, defect, status=status, original=original)


def part(pid, length, width, *, order=None, material="m", premium=False):
    return PartSpec(pid, order or pid, material, length, width, premium)


def row(pid, rid="NEW", x=5, y=5, rot=0, lock="none"):
    coords = (None, None, None) if rid == "NEW" else (x, y, rot)
    return Placement(part_id=pid, remnant_id=rid, x_mm=coords[0], y_mm=coords[1], rot=coords[2], lock_kind=lock)


def task(stocks, parts, quota, **kwargs):
    mats = {mid: MaterialSpec(mid, mid == "t", Decimal(1000), mid, 4) for mid in ("m", "t")}
    snap = Snapshot("tiny", mats, {r.remnant_id: r for r in stocks}, {p.part_id: p for p in parts})
    return input_from_snapshot(snap, config=SolverConfig(profile="quick", workers=1, seed=17,
        minimum_free_remnants=quota, time_limit_seconds=1), **kwargs)


def draft(data, rows):
    # Disagree with true objective on purpose: neither selector nor validator may trust this total.
    supplied = CutMetrics(covered_area_mm2=999999, total_area_mm2=999999, coverage=1, replacement_value_tg="0",
                          invalid=0, missing=0, fully_covered_orders=99)
    plan = CutPlan(dataset_id=data.dataset_id, plan_id="draft", revision=0, status="draft",
                   placements=rows, metrics=supplied, free_original_remnant_ids=[], search_status="limited")
    return capture(data, plan)


def assert_checked(data, plan, area, free):
    coherent = canonical_candidate(data, plan)
    assert coherent is not None and official_check(data, coherent) == 0
    assert len(coherent.placements) == len(data.parts)
    assert coherent.metrics.covered_area_mm2 == area
    assert coherent.metrics.invalid == coherent.metrics.missing == 0
    assert set(coherent.free_original_remnant_ids) == set(free)


def two_bins():
    data = task([stock("A", 70, 40), stock("B", 30, 30)], [part("L", 20, 20), part("S", 10, 10)], 1)
    return data, draft(data, [row("L", "A"), row("S", "B")]), draft(data, [row("L"), row("S")])


def test_refit_can_recover_area_and_stronger_incumbent_survives():
    data, raw, baseline = two_bins()
    result = project(data, raw, baseline)
    assert result.released == ("B",)
    assert_checked(data, result.best, 400, ["B"])
    selected, new = refit(data, result)
    assert_checked(data, new, 500, ["B"])
    assert selected == new
    strong = draft(data, [row("L", "A", 6), row("S", "A", 29)])
    preserved = project(data, raw, strong)
    assert preserved.best.placements == strong.placements
    assert refit(data, preserved)[0].placements == strong.placements


def commitments():
    locks = [row("T", "O", 0, 0, 1, "placement"), row("K", "A", lock="assignment")]
    data = task([stock("A"), stock("B"), stock("C", defect=True), stock("F", status="reserved"),
                 stock("O", 30, 20, material="t", status="reserved"), stock("X", status="reserved"),
                 stock("child", original=False), stock("gone", status="withdrawn")],
                [part("T", 20, 30, material="t"), part("K", 5, 5), part("L", 20, 20),
                 part("S", 10, 10), part("Y", 4, 5)], 2, locks=locks,
                occupied_remnant_ids=["O"], unavailable_remnant_ids=["X"])
    raw = draft(data, [*locks, row("L", "B"), row("S", "C"), row("Y", "child")])
    baseline = draft(data, [*locks, row("L"), row("S"), row("Y")])
    return data, raw, baseline


def test_protects_commitments_and_counts_only_eligible_originals():
    data, raw, baseline = commitments()
    result = project(data, raw, baseline)
    assert result.reason == "projected" and result.released == ("C",)
    assert_checked(data, result.best, 1045, ["C", "F"])
    got = {p.part_id: p for p in result.best.placements}
    assert got["T"] == raw.placements[0] and got["K"] == raw.placements[1]
    assert got["Y"].remnant_id == "child"
    refitted, _ = refit(data, result)
    assert canonical_candidate(data, refitted) is not None and official_check(data, refitted) == 0
    assert refitted.metrics.covered_area_mm2 >= 1045


@pytest.mark.parametrize("fault", ["duplicate", "missing", "unknown", "dataset", "occupied", "premium",
                                   "changed_rotation", "assignment_lock", "unavailable", "trim", "gap", "new_coords"])
def test_independent_violation_rejects_raw_before_any_group_can_hide_it(fault):
    data, raw, baseline = commitments()
    rows = raw.placements
    if fault == "duplicate":
        rows.append(rows[-1])
    elif fault == "missing":
        rows.pop()
    elif fault == "unknown":
        rows[-1] = row("other", "child")
    elif fault == "dataset":
        raw.dataset_id = "elsewhere"
    elif fault == "occupied":
        rows[-1] = row("Y", "O")
    elif fault == "premium":
        next(p for p in data.parts if p.part_id == "S").premium = True
    elif fault == "changed_rotation":
        rows[0] = row("T", "O", 0, 0, 0)
    elif fault == "assignment_lock":
        rows[1] = row("K")
    elif fault == "unavailable":
        rows[-1] = row("Y", "X")
    elif fault == "trim":
        rows[3] = row("S", "C", 4)
    elif fault == "gap":
        rows[-1] = row("Y", "C", 16)
    elif fault == "new_coords":
        rows[-1] = row("Y").model_copy(update={"x_mm": 0})
    raw, baseline = capture(data, raw), capture(data, baseline)
    result = project(data, raw, baseline)
    assert result.reason == "invalid_before_quota" and result.projected is None
    assert result.best.placements == baseline.placements
    assert_checked(data, result.best, 625, ["B", "C", "F"])


@pytest.mark.parametrize("bad", ["two_parts", "size", "orientation"])
def test_tempered_rejection_before_projecting(bad):
    data = task([stock("T", 30, 20, material="t"), stock("A")],
                [part("p", 22, 32, material="t"), part("q", 20, 30, material="t"), part("s", 10, 10)], 1)
    baseline = draft(data, [row("p"), row("q"), row("s")])
    raw = draft(data, [row("p", "T", 0, 0, 1), row("q"), row("s", "A")])
    if bad == "two_parts":
        raw.placements[1] = row("q", "T", 0, 0, 1)
    elif bad == "size":
        data.parts[0].dimensions.length_mm = 23
    elif bad == "orientation":
        raw.placements[0].rot = 0
    assert project(data, capture(data, raw), capture(data, baseline)).reason == "invalid_before_quota"


def test_no_verified_baseline_or_impossible_quota_cannot_publish():
    data, raw, baseline = two_bins()
    with pytest.raises(ValueError, match="verified incumbent"):
        project(data, raw, raw)
    data.config.minimum_free_remnants = 3
    with pytest.raises(ValueError, match="verified incumbent"):
        project(data, capture(data, raw), capture(data, baseline))


def test_group_projection_matches_exhaustive_primary_area_on_each_quota():
    sizes = [9, 15, 10, 18, 7]
    ids = [f"R{i}" for i in range(len(sizes))]
    stocks = [stock(rid) for rid in ids] + [stock("child", original=False)]
    parts = [part(f"p{i}", side, side) for i, side in enumerate(sizes)] + [part("childpart", 10, 10)]
    data = task(stocks, parts, 0)
    raw = draft(data, [row(f"p{i}", rid) for i, rid in enumerate(ids)] + [row("childpart", "child")])
    baseline = draft(data, [row(p.part_id) for p in parts])
    for quota in range(len(ids) + 1):
        data.config.minimum_free_remnants = quota
        best = project(data, capture(data, raw), capture(data, baseline)).best
        areas = []
        for k in range(len(ids) + 1):
            for removed in itertools.combinations(ids, k):
                witness = draft(data, [row(p.part_id) if p.remnant_id in removed else p for p in raw.placements])
                checked = canonical_candidate(data, witness)
                if checked is not None:
                    assert official_check(data, checked) == 0
                    areas.append(checked.metrics.covered_area_mm2)
        assert best.metrics.covered_area_mm2 == max(areas)
        assert official_check(data, best) == 0


def test_equal_area_deletion_is_not_an_order_optimizer():
    data = task([stock("A"), stock("B")], [part("a", 20, 10), part("b1", 10, 10, order="open"),
                part("b2", 10, 10, order="open"), part("outside", 90, 90, order="open")], 1)
    raw = draft(data, [row("a", "A"), row("b1", "B"), row("b2", "B", 18), row("outside")])
    baseline = draft(data, [row("a", "A"), row("b1"), row("b2"), row("outside")])
    result = project(data, raw, baseline)
    assert result.released == ("A",)
    assert_checked(data, result.projected, 200, ["A"])
    assert_checked(data, result.best, 200, ["B"])
    assert result.projected.metrics.fully_covered_orders == 0
    assert result.best.metrics.fully_covered_orders == 1


def test_changed_reservation_digest_and_rules_reject_carryover():
    data, raw, baseline = two_bins()
    old_result = project(data, raw, baseline)
    data.reservation_state_sha256 = "f" * 64
    with pytest.raises(ValueError, match="binding mismatch"):
        project(data, raw, baseline)
    with pytest.raises(ValueError, match="binding mismatch"):
        refit(data, old_result)
    current = draft(data, [row("L"), row("S")])
    assert project(data, raw, current).reason == "raw_snapshot_mismatch"
    assert list(admissible_groups(data, raw, current, official_check)) == []
    tampered = capture(data, raw)
    tampered.evidence["quota_research_binding"] = "changed"
    assert project(data, tampered, current).reason == "raw_snapshot_mismatch"


def test_isolated_group_provenance_preserves_required_occupied_and_unoccupied_locks():
    data, raw, baseline = commitments()
    groups = dict(admissible_groups(data, raw, baseline, official_check))
    assert set(groups) == {"A", "B", "C", "O", "child"}
    for rid, verified in groups.items():
        rows = {p.part_id: p for p in verified.placements}
        assert rows["T"] == data.locks[0] and rows["K"] == data.locks[1]
        assert canonical_candidate(data, verified) is not None
        assert any(row.remnant_id == rid for row in rows.values())
    assert list(admissible_groups(data, raw, baseline, lambda *args: 1)) == []
