"""Independent tiny exhaustive geometry oracle and rational-certificate tampering."""

from copy import deepcopy
from itertools import product

import pytest

from glassflow.contracts.cutting import AreaCertificate, Placement, SolverConfig
from glassflow.modules.cutting.conversion import input_from_snapshot
from glassflow.modules.cutting.domain import Assignment
from glassflow.modules.cutting.engine import CuttingEngine
from glassflow.modules.cutting.geometry import validate_plan
from glassflow.modules.cutting.proofs import create_certificate, verify_certificate

from .conftest import make_snapshot


def tiny_optimum(snapshot):
    """Enumerate all integer-grid placements, independent of solver/pattern generation."""
    choices = []
    for pid in snapshot.part_order:
        part = snapshot.parts[pid]
        options = [Assignment(pid, "NEW")]
        for rid, remnant in snapshot.remnants.items():
            for rot in (0, 1):
                w, h = (part.width_mm, part.length_mm) if rot else (part.length_mm, part.width_mm)
                options.extend(Assignment(pid, rid, x, y, rot)
                    for x in range(5, remnant.length_mm - 5 - w + 1)
                    for y in range(5, remnant.width_mm - 5 - h + 1))
        choices.append(options)
    optimum = 0
    for assignments in product(*choices):
        report = validate_plan(snapshot, assignments)
        if report.valid:
            optimum = max(optimum, sum(snapshot.parts[p].area for p in report.ok_part_ids))
    return optimum


@pytest.mark.parametrize("length,width,part_dims", [(12, 12, [(2, 2)] * 3),
    (15, 15, [(1, 1)] * 3), (15, 14, [(3, 2), (2, 3)])])
def test_certificate_encloses_exact_new_geometry(length, width, part_dims):
    snapshot = make_snapshot([("new-stock", "clear-4", length, width, False)],
        [(f"new-part-{i}", f"order-{i}", "clear-4", w, h, False) for i, (w, h) in enumerate(part_dims)])
    data = input_from_snapshot(snapshot, config=SolverConfig(profile="quick", time_limit_seconds=1, minimum_free_remnants=0))
    certificate = create_certificate(data, seconds=.1)
    plan = CuttingEngine().solve(data)
    report = verify_certificate(data, certificate, plan)
    exact = tiny_optimum(snapshot)
    assert plan.metrics.covered_area_mm2 <= exact
    assert exact * certificate.denominator <= certificate.upper_bound_numerator_mm2
    if report.certified_area_optimal:
        assert plan.metrics.covered_area_mm2 == exact
    assert report.lexicographic_stage == "primary_area"


def test_tempered_tolerance_does_not_use_physical_sheet_area_cap():
    snapshot = make_snapshot([("tempered", "temp-6", 100, 100, False)],
        [("larger-by-tolerance", "O", "temp-6", 102, 102, False), ("another", "O2", "temp-6", 101, 101, False)])
    data = input_from_snapshot(snapshot)
    certificate = create_certificate(data, seconds=.1)
    assert certificate.upper_bound_numerator_mm2 >= 10404 * certificate.denominator
    assert verify_certificate(data, certificate).certificate_verified


def test_complete_columns_input_rules_and_dual_tampering_rejected():
    snapshot = make_snapshot([("R-new", "clear-4", 15, 15, False)],
        [("P-new", "O", "clear-4", 2, 2, False), ("Q-new", "O2", "clear-4", 2, 2, False)])
    data = input_from_snapshot(snapshot)
    good = create_certificate(data, seconds=.1)
    for mutate in (lambda c: c["columns"].pop(),
                   lambda c: c.update(upper_bound_numerator_mm2=c["upper_bound_numerator_mm2"] + 1),
                   lambda c: c.update(rules_sha256="changed"),
                   lambda c: c["constraints"][0].update(dual_numerator=0)):
        changed = deepcopy(good.model_dump(mode="json"))
        mutate(changed)
        with pytest.raises(ValueError):
            verify_certificate(data, AreaCertificate.model_validate(changed))
    changed_input = data.model_copy(deep=True)
    changed_input.remnants[0].version += 1
    with pytest.raises(ValueError, match="input/rules"):
        verify_certificate(changed_input, good)


def test_no_eligible_columns_is_verified_zero_not_false_solver_optimal():
    data = input_from_snapshot(make_snapshot([("small", "clear-4", 20, 20, False)],
        [("too-large", "O", "clear-4", 100, 100, False)]))
    certificate = create_certificate(data, seconds=.01)
    report = verify_certificate(data, certificate)
    assert report.upper_bound_numerator_mm2 == 0
    assert not report.certified_area_optimal  # No feasible-plan evidence was supplied.


def test_current_http_certificate_and_tampered_download(app_client):
    from .conftest import register
    from .test_inventory_api import solve

    app, client = app_client
    register(app, "cert-http", make_snapshot([("current-id", "clear-4", 20, 20, False)],
        [("current-part", "order-current", "clear-4", 2, 2, False)]))
    plan = solve(app, client, dataset="cert-http", config={"profile": "quick", "time_limit_seconds": 1,
                                                          "minimum_free_remnants": 0})
    response = client.get(f"/api/v1/plans/{plan['plan_id']}/quality-certificate", params={"dataset_id": "cert-http"})
    assert response.status_code == 200, response.text
    bundle = response.json()
    assert bundle["report"]["certificate_verified"] and bundle["report"]["certified_area_optimal"]
    body = {"dataset_id": "cert-http", "base_plan_id": plan["plan_id"], "certificate": bundle["certificate"]}
    assert client.post("/api/v1/cutting/certificates/verify", json=body).status_code == 200
    body["certificate"]["upper_bound_numerator_mm2"] -= 1
    assert client.post("/api/v1/cutting/certificates/verify", json=body).status_code == 422


@pytest.mark.parametrize("availability", ["consumed", "withdrawn", "reserved"])
def test_fixed_occupied_area_not_lost_or_laundered_as_new_feasible(availability):
    data = input_from_snapshot(make_snapshot([("fixed", "clear-4", 12, 12, False),
        ("remaining", "clear-4", 12, 12, False)],
        [("fixed-part", "fixed-order", "clear-4", 2, 2, False),
         ("next-part", "next-order", "clear-4", 2, 2, False)]))
    data.remnants[0].status = availability
    data.occupied_remnant_ids = ["fixed"]
    data.unavailable_remnant_ids = ["fixed"]
    data.locks = [Placement(part_id="fixed-part", remnant_id="fixed", x_mm=5, y_mm=5, rot=0,
                            lock_kind="placement")]
    certificate = create_certificate(data, seconds=.1)
    # Independent tiny optimum: fixed part=4 plus one remaining part=4.
    assert certificate.upper_bound_numerator_mm2 >= 8 * certificate.denominator
    report = verify_certificate(data, certificate)
    assert report.feasible_area_mm2 is None and not report.certified_area_optimal


@pytest.mark.parametrize("restriction", ["free_quota", "occupied", "foreign_owner", "placement_lock"])
def test_single_original_constrained_exact_oracle(restriction):
    data = input_from_snapshot(make_snapshot([("only", "clear-4", 25, 25, False)],
        [("p", "o", "clear-4", 10, 10, False)]),
        config=SolverConfig(profile="quick", time_limit_seconds=2, minimum_free_remnants=0))
    plan = CuttingEngine().solve(data)
    assert plan.metrics.covered_area_mm2 == 100
    previous = create_certificate(data)
    if restriction == "free_quota":
        data.config.minimum_free_remnants = 1
    elif restriction == "occupied":
        data.occupied_remnant_ids = ["only"]
    elif restriction == "foreign_owner":
        data.remnants[0].status = "reserved"
        data.unavailable_remnant_ids = ["only"]
    else:
        data.locks = [Placement(part_id="p", remnant_id="only", x_mm=6, y_mm=6, rot=0, lock_kind="placement")]
    report = verify_certificate(data, create_certificate(data), plan)
    assert report.feasible_area_mm2 is None and not report.certified_area_optimal
    with pytest.raises(ValueError, match="input/rules"):
        verify_certificate(data, previous)
    feasible = CuttingEngine().solve(data)
    expected = 100 if restriction == "placement_lock" else 0
    assert feasible.metrics.covered_area_mm2 == expected
    assert verify_certificate(data, create_certificate(data), feasible).feasible_area_mm2 == expected


@pytest.mark.parametrize("kind", ["assignment", "placement"])
def test_tempered_required_pair_wins_before_larger_competitor(kind):
    data = input_from_snapshot(make_snapshot([("t", "temp-6", 100, 70, False)],
        [("required", "o", "temp-6", 69, 98, False), ("larger", "o", "temp-6", 102, 72, False)]),
        config=SolverConfig(profile="quick", time_limit_seconds=2, minimum_free_remnants=0))
    data.locks = [Placement(part_id="required", remnant_id="t", x_mm=0, y_mm=0, rot=1, lock_kind=kind)]
    plan = CuttingEngine().solve(data)
    assert plan.status == "validated" and plan.metrics.covered_area_mm2 == 69 * 98
    assert [(p.remnant_id, p.rot) for p in plan.placements] == [("t", 1), ("NEW", None)]
    data.locks.append(Placement(part_id="larger", remnant_id="t", lock_kind="assignment"))
    conflict = CuttingEngine().solve(data)
    assert conflict.status == "invalid" and any(i.code == "LOCK_CONFLICT" for i in conflict.issues)


def test_http_certificate_no_false_optimum_when_free_original_lost(app_client):
    from .conftest import register
    from .test_inventory_api import solve

    app, client = app_client
    dataset = "quota-http"
    register(app, dataset, make_snapshot([("fit", "clear-4", 25, 25, False),
        ("spare", "mirror-4", 25, 25, False)], [("p", "o", "clear-4", 10, 10, False)]))
    plan = solve(app, client, dataset=dataset,
        config={"profile": "quick", "time_limit_seconds": 2, "minimum_free_remnants": 1})
    path = f"/api/v1/plans/{plan['plan_id']}/quality-certificate"
    initial = client.get(path, params={"dataset_id": dataset}).json()
    assert initial["report"]["certified_area_optimal"]
    blocked = client.post("/api/v1/remnants/spare/withdraw", json={
        "dataset_id": dataset, "expected_version": 0, "reason": "Physical damage"})
    assert blocked.status_code == 200, blocked.text
    previous = client.post("/api/v1/cutting/certificates/verify", json={
        "dataset_id": dataset, "base_plan_id": plan["plan_id"], "certificate": initial["certificate"]})
    assert previous.status_code == 422
    after = client.get(path, params={"dataset_id": dataset}).json()
    assert after["report"]["feasible_area_mm2"] is None and not after["report"]["certified_area_optimal"]
    assert initial["certificate"]["snapshot_sha256"] != after["certificate"]["snapshot_sha256"]


def test_strip_relaxation_strict_tiny_gain_and_tamper():
    # Usable 11×4 stock and three 3×3 squares. Two fit side by side;
    # every three require 15 mm including two 3 mm gaps on x.
    data = input_from_snapshot(make_snapshot([("r", "clear-4", 21, 14, False)],
        [(f"p{i}", f"o{i}", "clear-4", 3, 3, False) for i in range(3)]),
        config=SolverConfig(minimum_free_remnants=0))
    plain = create_certificate(data, seconds=1)
    tight = create_certificate(data, seconds=1, strips=True)
    assert tight.denominator == plain.denominator
    assert tight.upper_bound_numerator_mm2 < plain.upper_bound_numerator_mm2
    assert tiny_optimum(make_snapshot([("r", "clear-4", 21, 14, False)],
        [(f"p{i}", f"o{i}", "clear-4", 3, 3, False) for i in range(3)])) == 18
    assert 18 * tight.denominator <= tight.upper_bound_numerator_mm2
    for attack in ("coefficient", "subset", "capacity", "change_axis"):
        bad = tight.model_copy(deep=True)
        strip = next(r for r in bad.constraints if r.kind == "strip_x")
        index = next(iter(strip.coefficients))
        if attack == "coefficient":
            strip.coefficients[index] += 1
        elif attack == "subset":
            del strip.coefficients[index]
        elif attack == "capacity":
            strip.rhs += 1
        else:
            strip.kind = "strip_y"
        with pytest.raises(ValueError):
            verify_certificate(data, bad)


def test_strip_tests_every_feasible_rotation_and_excludes_tempered():
    from glassflow.contracts.cutting import DualInequality
    from glassflow.modules.cutting.proofs import bound_snapshot, columns_for, expected_coefficients

    data = input_from_snapshot(make_snapshot([("r", "clear-4", 26, 20, False), ("t", "temp-6", 100, 90, False)],
        [("turnable", "o1", "clear-4", 3, 9, False), ("tall", "o2", "clear-4", 7, 8, False),
         ("tempered", "o3", "temp-6", 102, 91, False)]))
    snap = bound_snapshot(data)
    columns = columns_for(data, snap)
    row = DualInequality(kind="strip_x", object_id="r", coefficients={}, rhs=19, dual_numerator=0)
    assert expected_coefficients(row, columns, snap) == {
        str(i): 10 for i, c in enumerate(columns) if c.part_id == "tall"}
    row.object_id = "t"
    with pytest.raises(ValueError, match="ordinary"):
        expected_coefficients(row, columns, snap)


def test_quality_certificate_requires_own_committed_reservation(app_client):
    from .conftest import register
    from .test_inventory_api import commit, solve

    app, client = app_client
    dataset = "two-revisions"
    register(app, dataset, make_snapshot([("r", "clear-4", 25, 25, False)],
        [("p", "o", "clear-4", 10, 10, False)]))
    config = {"profile": "quick", "time_limit_seconds": 2, "minimum_free_remnants": 0}
    owner = solve(app, client, dataset=dataset, config=config)
    other = solve(app, client, dataset=dataset, config=config)
    assert owner["plan_id"] != other["plan_id"]
    assert commit(client, dataset, owner, owner="order-A").status_code == 200
    def report(plan):
        return client.get(f"/api/v1/plans/{plan['plan_id']}/quality-certificate",
                          params={"dataset_id": dataset, "revision": plan["revision"]}).json()["report"]
    assert report(owner)["certified_area_optimal"]
    foreign = report(other)
    assert foreign["feasible_area_mm2"] is None and not foreign["certified_area_optimal"]
    attempted = commit(client, dataset, other, owner="order-B")
    assert attempted.status_code == 409 and attempted.json()["code"] == "COMMITMENT_OWNER_CHANGED"
    assert report(owner)["certified_area_optimal"]
    assert commit(client, dataset, other, owner="order-A").status_code == 200
    assert report(other)["certified_area_optimal"]


@pytest.mark.parametrize("mode,expected_best", [("open", 8), ("quota", 4), ("occupied", 8),
                                                ("foreign", 4), ("foreign_and_quota", 0)])
def test_exhaustive_constrained_witnesses_on_two_exact_fit_pieces(mode, expected_best):
    # Each 12×12 stock has exactly one valid 2×2 footprint (5,5). This oracle
    # enumerates all nine assignment pairs directly, independent of runtime geometry and metrics.
    ids = ["r1", "r2"]
    data = input_from_snapshot(make_snapshot([(r, "clear-4", 12, 12, False) for r in ids],
        [(p, "o", "clear-4", 2, 2, False) for p in ["p1", "p2"]]),
        config=SolverConfig(profile="quick", minimum_free_remnants=0))
    if mode in {"quota", "foreign_and_quota"}:
        data.config.minimum_free_remnants = 1
    if mode == "occupied":
        data.occupied_remnant_ids = ["r1"]
        data.remnants[0].status = "reserved"
        data.locks = [Placement(part_id="p1", remnant_id="r1", x_mm=5, y_mm=5, rot=0, lock_kind="placement")]
    if mode in {"foreign", "foreign_and_quota"}:
        data.unavailable_remnant_ids = ["r1"]
        data.remnants[0].status = "reserved"
    template = CuttingEngine().solve(data)
    certificate = create_certificate(data, seconds=.05)
    areas = []
    for assignment in product(["NEW", *ids], repeat=2):
        used = [rid for rid in assignment if rid != "NEW"]
        unavailable = set(data.unavailable_remnant_ids) | set(data.occupied_remnant_ids)
        allowed = (len(set(used)) == len(used) and not set(used).intersection(data.unavailable_remnant_ids)
                   and len(set(ids) - unavailable - set(used)) >= data.config.minimum_free_remnants
                   and (mode != "occupied" or assignment[0] == "r1"))
        witness = template.model_copy(update={"placements": [
            Placement(part_id=pid, remnant_id=rid, x_mm=5, y_mm=5, rot=0) if rid != "NEW"
            else Placement(part_id=pid, remnant_id=rid) for pid, rid in zip(("p1", "p2"), assignment, strict=True)]})
        result = verify_certificate(data, certificate, witness)
        assert result.feasible_area_mm2 == (4 * len(used) if allowed else None)
        if allowed:
            areas.append(4 * len(used))
        if result.certified_area_optimal:
            assert result.feasible_area_mm2 == expected_best
    assert max(areas) == expected_best
    assert expected_best * certificate.denominator <= certificate.upper_bound_numerator_mm2
