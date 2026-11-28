"""Independent replay rejects altered operations and preserves physical area exactly."""

import pytest

from glassflow.contracts.cutting import CutOperation, ProductionProfile
from glassflow.modules.cutting.domain import Assignment
from glassflow.modules.cutting.production import build_program, production_alternative, replay_program

from .conftest import make_snapshot


def profile(kerf=0):
    return ProductionProfile(technology="guillotine_rectangular", equipment_ref="Synthetic test equipment",
                             kerf_mm=kerf, confirmed_by="Synthetic operator", note="Explicit synthetic kerf, not the contest gap")


@pytest.mark.parametrize("kerf", [0, 1, 3])
def test_program_covers_parts_offcuts_and_explicit_losses(kerf):
    snapshot = make_snapshot([("parent", "clear-4", 600, 400, False)],
        [("left", "O1", "clear-4", 100, 100, False), ("right", "O2", "clear-4", 200, 150, False)])
    placements = [Assignment("left", "parent", 5, 5, 0), Assignment("right", "parent", 250, 5, 0)]
    remnant = snapshot.remnants["parent"]
    program = build_program(snapshot.dataset_id, remnant, snapshot.parts, placements, profile(kerf))
    assert program.status == "certified_sequence"
    result = replay_program(program, remnant, snapshot.parts, placements)
    assert result["manufactured_physical_area_mm2"] == 40000
    assert result["parent_area_mm2"] == result["manufactured_physical_area_mm2"] + result["planned_offcut_area_mm2"] + result["modelled_kerf_area_mm2"]
    assert result["modelled_kerf_area_mm2"] == 0 if kerf == 0 else result["modelled_kerf_area_mm2"] > 0
    assert not result["physical_execution_confirmed"]


def test_program_tampering_and_reuse_rejected():
    snapshot = make_snapshot([("parent", "clear-4", 600, 400, False)], [("part", "O", "clear-4", 100, 100, False)])
    placements = [Assignment("part", "parent", 5, 5, 0)]
    remnant = snapshot.remnants["parent"]
    valid = build_program(snapshot.dataset_id, remnant, snapshot.parts, placements, profile())
    changed = valid.model_copy(deep=True)
    changed.operations[0].coordinate_mm = 50
    with pytest.raises(ValueError):
        replay_program(changed, remnant, snapshot.parts, placements)
    changed = valid.model_copy(deep=True)
    changed.part_leaf_ids["part"] = "missing-output"
    with pytest.raises(ValueError):
        replay_program(changed, remnant, snapshot.parts, placements)
    reused = valid.model_copy(deep=True)
    reused.operations.append(CutOperation(input_node="root", axis="x", coordinate_mm=200, first_node="again-a", second_node="again-b"))
    with pytest.raises(ValueError):
        replay_program(reused, remnant, snapshot.parts, placements)
    altered = valid.model_copy(update={"input_sha256": "changed-input"})
    with pytest.raises(ValueError):
        replay_program(altered, remnant, snapshot.parts, placements)


def test_non_slicing_or_incompatible_profile_is_honest_not_certified():
    snapshot = make_snapshot([("parent", "clear-4", 600, 400, False)], [("part", "O", "clear-4", 100, 100, False)])
    placements = [Assignment("part", "parent", 5, 5, 0)]
    result = build_program(snapshot.dataset_id, snapshot.remnants["parent"], snapshot.parts, placements, profile(10))
    assert result.status == "not_certified" and result.reasons_ru
    alternative = production_alternative(snapshot, placements, "parent", profile(10))
    assert alternative is not None and alternative.program.status == "certified_sequence"
    assert alternative.changed_part_ids == ["part"] and alternative.delta_covered_area_mm2 == 0


def test_tempered_whole_piece_has_no_cut_or_extra_child():
    snapshot = make_snapshot([("parent", "temp-6", 100, 100, False)], [("part", "O", "temp-6", 102, 100, False)])
    placements = [Assignment("part", "parent", 0, 0, 0)]
    program = build_program(snapshot.dataset_id, snapshot.remnants["parent"], snapshot.parts, placements, profile(), tempered=True)
    assert program.operations == []
    result = replay_program(program, snapshot.remnants["parent"], snapshot.parts, placements, tempered=True)
    assert result["manufactured_physical_area_mm2"] == 10000 and result["planned_offcut_area_mm2"] == 0
