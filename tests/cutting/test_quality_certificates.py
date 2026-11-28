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
