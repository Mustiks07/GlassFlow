"""Independent changed-data checks, authored after pre-fix protocol freeze.

Actual HTTP imports/services/SQLite plus a separately implemented tiny integer oracle.
No browser, EXE, live model or human-measurement claim is made by these tests.
"""

import importlib.util
import itertools
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from glassflow.contracts.cutting import AreaCertificate, SolverConfig
from glassflow.main import create_app
from glassflow.modules.cutting.conversion import input_from_snapshot
from glassflow.modules.cutting.domain import MaterialSpec, PartSpec, RemnantSpec, Snapshot
from glassflow.modules.cutting.proofs import create_certificate, verify_certificate

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("independent_frozen_http", Path(__file__).with_name("run_frozen_http.py"))
frozen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frozen)
API = "/api/v1"


def post(client, path, body=None, status=200, key=None):
    response = client.post(API + path, json=body, headers={"Idempotency-Key": key or uuid.uuid4().hex})
    assert response.status_code == status, response.text
    return response.json()


@pytest.fixture
def runtime(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        client.get(API + "/session")
        source = frozen.imported(client)
        work = post(client, f"/datasets/{source['dataset_id']}/working-copy", {"name": "Unseen workflow exam"})
        yield client, work["dataset_id"], source["kb_version"], tmp_path


def request(d, kb, length=31, width=23, quantity=1):
    return dict(dataset_id=d, kb_version=kb, catalog_product_id="exam-q29-41", customer_id="exam-customer-73",
        dimensions=dict(length_mm=length, width_mm=width), quantity=quantity, processing=dict(kind="none"),
        inventory_mode="free_whole_remnants")


def order_action(client, sheet, operation, **extra):
    return post(client, f"/order-sheets/{sheet['order_id']}/{operation}", dict(dataset_id=sheet["dataset_id"],
        expected_version=sheet["version"], operator="exam-manager-73", note="Independent operator confirmation", **extra))


def ordered(client, d, kb, rid, length=31, width=23):
    quote = post(client, "/quotes", request(d, kb, length, width))
    quote = post(client, f"/quotes/{quote['quote_id']}/confirm", dict(dataset_id=d,
        expected_revision=quote["revision"], confirmed_by="exam-manager-73"))
    sheet = post(client, "/order-sheets", dict(dataset_id=d, customer_ref="exam-customer-73", request_text="Changed-data execution"))
    current = client.get(API + f"/remnants/{rid}", params={"dataset_id": d}).json()
    sheet = order_action(client, sheet, "bind", quote_id=quote["quote_id"], quote_revision=quote["revision"],
        remnant_id=rid, remnant_version=current["version"])
    for action in ("confirm", "reserve", "warehouse-check", "handover"):
        sheet = order_action(client, sheet, action)
    return sheet


def manufactured(client, sheet):
    body = dict(dataset_id=sheet["dataset_id"], subject_type="order", subject_id=sheet["order_id"],
        expected_version=sheet["version"], execution_ref="exam-physical-" + uuid.uuid4().hex,
        execution_version=1, operator="exam-warehouse", note="Operator physically checked all dimensions", discrepancy_reason="")
    template = post(client, "/cutting/execution-template", body)
    execution = post(client, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")})
    body |= {k: execution[k] for k in ("execution_ref", "execution_version")}
    receipt = post(client, "/material-use", body)
    assert post(client, "/material-use", body)["usage_id"] == receipt["usage_id"]
    return execution


def output_body(client, d, rid, execution, child_id, length, width, x, y):
    parent = client.get(API + f"/remnants/{rid}", params={"dataset_id": d}).json()
    return dict(dataset_id=d, expected_version=parent["version"], execution_ref=execution["execution_ref"],
        execution_version=execution["execution_version"], operator="exam-warehouse", children=[dict(remnant_id=child_id,
        dimensions=dict(length_mm=length, width_mm=width), location_raw="NX verified output", x_mm=x, y_mm=y)])


def test_private_F02_F04_F05_F06_F07_actual_two_generations(runtime):
    client, d, kb, directory = runtime
    sheet = ordered(client, d, kb, "NX-R73")
    execution = manufactured(client, sheet)
    body = output_body(client, d, "NX-R73", execution, "NX-child-17", 500, 400, 100, 100)
    overlap = deepcopy(body)
    overlap["children"].append(dict(remnant_id="NX-overlap", dimensions=dict(length_mm=100, width_mm=100),
        location_raw="overlap", x_mm=120, y_mm=120))
    assert post(client, "/remnants/NX-R73/children", overlap, status=422)["code"] == "OUTPUT_OVERLAP"
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: client.post(API + "/remnants/NX-R73/children", json=body,
            headers={"Idempotency-Key": uuid.uuid4().hex}), range(2)))
    assert sorted(r.status_code for r in responses) == [200, 409]
    first = next(r.json() for r in responses if r.status_code == 200)
    assert first["children"][0]["status"] == "available"
    repeated = deepcopy(body)
    repeated["expected_version"] = first["remnant"]["version"]
    repeated["children"][0]["remnant_id"] = "NX-new-identity"
    assert post(client, "/remnants/NX-R73/children", repeated, status=409)["code"] == "OUTPUTS_ALREADY_RECORDED"
    next_sheet = ordered(client, d, kb, "NX-child-17", 41, 29)
    next_execution = manufactured(client, next_sheet)
    child_body = output_body(client, d, "NX-child-17", next_execution, "NX-grandchild-19", 400, 200, 70, 70)
    result = post(client, "/remnants/NX-child-17/children", child_body)
    assert result["children"][0]["status"] == "available" and not result["children"][0]["original"]
    grand = post(client, "/quotes", request(d, kb, 21, 17))
    assert any(c["remnant_id"] == "NX-grandchild-19" for c in grand["candidate_refs"])
    # Restart opens the same actual SQLite. New keys/IDs cannot duplicate the output.
    with TestClient(create_app(directory, testing=True)) as restarted:
        restarted.get(API + "/session")
        child_body["expected_version"] = result["remnant"]["version"]
        child_body["children"][0]["remnant_id"] = "NX-after-crash"
        assert post(restarted, "/remnants/NX-child-17/children", child_body, status=409)["code"] == "OUTPUTS_ALREADY_RECORDED"
        audit = restarted.get(API + "/cutting/material-balance-audit", params={"dataset_id": d}).json()
        assert audit["read_only"]


def test_private_D02_held_handed_over_cannot_consume_or_silently_release(runtime):
    client, d, kb, _ = runtime
    sheet = ordered(client, d, kb, "NX-R73")
    before = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    event = post(client, "/recovery/events", dict(dataset_id=d, event_kind="unavailable", remnant_id="NX-R73",
        expected_remnant_version=before["version"], operator="exam-warehouse", note="Observed missing piece", human_confirmed=True))
    assert event["hold_active"] and not event["domain_change_applied"]
    consume = post(client, "/remnants/NX-R73/consume", dict(dataset_id=d, expected_version=before["version"],
        reservation_id=before["active_reservation_id"], reason="Held piece cannot be used"), status=409)
    assert consume["code"] == "RECOVERY_HOLD"
    post(client, "/material-use/preview", dict(dataset_id=d, subject_type="order", subject_id=sheet["order_id"],
        expected_version=sheet["version"], execution_ref="held", execution_version=1, operator="exam-warehouse"), status=409)
    order_after = client.get(API + f"/order-sheets/{sheet['order_id']}", params={"dataset_id": d}).json()
    assert order_after == sheet
    after = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    assert after["active_reservation_id"] == before["active_reservation_id"]


def test_F06_shutdown_reopen_and_failed_output_transaction_are_durable(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        client.get(API + "/session")
        source = frozen.imported(client)
        d = post(client, f"/datasets/{source['dataset_id']}/working-copy", {"name": "Real reopen exam"})["dataset_id"]
        execution = manufactured(client, ordered(client, d, source["kb_version"], "NX-R73"))
        body = output_body(client, d, "NX-R73", execution, "NX-durable-child", 300, 200, 100, 100)
        failed = deepcopy(body)
        failed["children"].append(dict(remnant_id="NX-R73", dimensions=dict(length_mm=50, width_mm=50),
            location_raw="Duplicate ID forces rollback after first insert", x_mm=500, y_mm=400))
        post(client, "/remnants/NX-R73/children", failed, status=409)
        after_failure = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
        assert after_failure["version"] == body["expected_version"]
        assert client.get(API + "/remnants/NX-durable-child", params={"dataset_id": d}).status_code == 404
        accepted = post(client, "/remnants/NX-R73/children", body)
        body["expected_version"] = accepted["remnant"]["version"]
    # The first application lifespan and all its workers are closed before reopen.
    with TestClient(create_app(tmp_path, testing=True)) as restarted:
        restarted.get(API + "/session")
        child = restarted.get(API + "/remnants/NX-durable-child", params={"dataset_id": d}).json()
        assert child["status"] == "available"
        body["children"][0]["remnant_id"] = "NX-after-real-reopen"
        assert post(restarted, "/remnants/NX-R73/children", body, status=409)["code"] == "OUTPUTS_ALREADY_RECORDED"
        summary = restarted.get(API + "/material-use/summary", params={"dataset_id": d}).json()
        assert summary["confirmation_count"] == 1


def wait_job(client, job):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        value = client.get(API + f"/jobs/{job['job_id']}").json()
        if value["state"] not in {"queued", "running"}:
            assert value["state"] == "completed", value
            return value
        time.sleep(.1)
    pytest.fail("Tiny real worker did not complete within 25s")


def test_private_D05_NEW_missing_facts_inspection_material_and_semantic_receipt(runtime):
    client, d, _, _ = runtime
    post(client, "/remnants/NX-R73/withdraw", dict(dataset_id=d, expected_version=0, reason="Unavailable in exam"))
    job = post(client, "/cutting/solve", dict(dataset_id=d,
        config=dict(profile="quick", time_limit_seconds=1, minimum_free_remnants=0, workers=1)), status=202)
    value = wait_job(client, job)
    plan_id, revision = value["result"]["plan_id"], value["result"]["plan_revision"]
    need = client.get(API + f"/plans/{plan_id}/new-requirements", params={"dataset_id": d}).json()
    body = dict(dataset_id=d, plan_id=plan_id, revision=int(revision), inventory_version=need["inventory_version"], catalog_version=0)
    absent = post(client, "/procurement/plans", body)
    assert absent["status"] == "needs_data" and absent["total_sheet_price_tg"] is None
    fmt = dict(format_id="NX-format-87", material_id="clear-4", dimensions=dict(length_mm=200, width_mm=150),
        evidence_basis="Examiner synthetic confirmed format; not vendor data")
    catalog_response = client.put(API + "/procurement/catalog", json=dict(dataset_id=d, expected_version=0,
        operator="exam-procurement", human_confirmed=True, formats=[fmt]), headers={"Idempotency-Key": "catalog"})
    assert catalog_response.status_code == 200, catalog_response.text
    body["catalog_version"] = catalog_response.json()["version"]
    proposal = post(client, "/procurement/plans", body)
    assert proposal["status"] == "needs_data" and proposal["total_sheet_price_tg"] is None and proposal["sheets"]
    sid = proposal["sheets"][0]["sheet_id"]
    receipt = dict(dataset_id=d, expected_version=proposal["version"], receipt_ref="NX-delivery-91", sheet_ids=[sid],
        operator="exam-warehouse", human_confirmed_received=True, human_confirmed_inspection=True,
        inspections=[dict(sheet_id=sid, material_id="clear-4", dimensions=dict(length_mm=199, width_mm=149), defect=True)],
        location_raw="NX receiving bay", note="Independent real receiving confirmation")
    route = f"/procurement/plans/{proposal['procurement_id']}/receive"
    wrong = deepcopy(receipt)
    wrong["inspections"][0]["material_id"] = "clear-6"
    assert post(client, route, wrong, status=409)["code"] == "RECEIVED_MATERIAL_MISMATCH"
    with ThreadPoolExecutor(max_workers=2) as pool:
        receipts = list(pool.map(lambda _: post(client, route, receipt), range(2)))
    assert receipts[0] == receipts[1]
    delivered = receipts[0]["remnants"][0]
    assert delivered["defect"] and delivered["dimensions"] == dict(length_mm=199, width_mm=149)
    assert not delivered["original"] and receipts[0]["warnings"]
    changed_identity = receipt | dict(expected_version=receipts[0]["proposal_version"], receipt_ref="NX-new-delivery-id")
    assert post(client, route, changed_identity, status=409)["code"] == "SHEET_ALREADY_RECEIVED"


def test_D4_owner_stale_versions_semantic_retry_no_unconfirmed_inventory(runtime):
    client, d, kb, directory = runtime
    line = dict(line_id="NX-line-91", text="A known changed-price part", request=request(d, kb))
    created = post(client, "/assistant/intent-plans", dict(dataset_id=d, customer_ref="exam-customer-73",
        operator="exam-manager-73", request_text="Known part; preview only", goal="reserve", lines=[line]))
    assert created["total_tg"] is not None and created["basket_id"] is None
    assert client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()["status"] == "available"
    action = dict(dataset_id=d, expected_version=created["version"], customer_ref=created["customer_ref"],
        operator=created["operator"], step_id="create_basket", human_confirmed=True)
    route = f"/assistant/intent-plans/{created['plan_id']}/confirm"
    assert post(client, route, action | dict(operator="other-manager"), status=409)["code"] == "INTENT_OWNER_MISMATCH"
    post(client, route, action | dict(human_confirmed=False), status=422)
    applied = post(client, route, action)
    repeated = post(client, route, action | dict(expected_version=applied["version"], expected_basket_version=applied["basket_version"]))
    assert repeated == applied
    assert client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()["status"] == "available"
    post(client, route, action, status=409)
    with TestClient(create_app(directory, testing=True)) as restarted:
        restarted.get(API + "/session")
        stored = restarted.get(API + f"/assistant/intent-plans/{applied['plan_id']}", params={"dataset_id": d}).json()
        assert stored == applied
        assert post(restarted, route, action | dict(expected_version=stored["version"],
            expected_basket_version=stored["basket_version"])) == stored


def test_D4_same_transport_key_replays_successful_line_clarification(runtime):
    client, d, kb, _ = runtime
    created = post(client, "/assistant/intent-plans", dict(dataset_id=d, customer_ref="exam-customer-73",
        operator="exam-manager-73", request_text="Known and unknown lines", lines=[
            dict(line_id="known", text="Known", request=request(d, kb)),
            dict(line_id="unknown", text="Unspecified second product", request=None)]))
    body = dict(dataset_id=d, expected_version=created["version"], customer_ref=created["customer_ref"],
        operator=created["operator"], text="Second clarified part", request=request(d, kb, 29, 17))
    route = API + f"/assistant/intent-plans/{created['plan_id']}/lines/unknown"
    headers = {"Idempotency-Key": "same-clarification-transport-key"}
    first = client.put(route, json=body, headers=headers)
    assert first.status_code == 200, first.text
    repeated = client.put(route, json=body, headers=headers)
    assert repeated.status_code == 200, repeated.text
    assert repeated.json() == first.json()


def test_D5_HTTP_certificate_rechecks_current_rules_and_does_not_reuse_consumed_plan(runtime):
    client, d, _, _ = runtime
    job = post(client, "/cutting/solve", dict(dataset_id=d, config=dict(profile="quick",
        time_limit_seconds=1, minimum_free_remnants=0, workers=1)), status=202)
    result = wait_job(client, job)["result"]
    plan_id, revision = result["plan_id"], result["plan_revision"]
    route = API + f"/plans/{plan_id}/quality-certificate"
    response = client.get(route, params={"dataset_id": d})
    assert response.status_code == 200, response.text
    bundle = response.json()
    assert bundle["certificate"]["columns"] == [dict(part_id="NX-P91", remnant_id="NX-R73")]
    assert bundle["report"]["certificate_verified"] and bundle["report"]["certified_area_optimal"]
    assert bundle["report"]["feasible_area_mm2"] == 31 * 23
    verify = dict(dataset_id=d, base_plan_id=plan_id, certificate=bundle["certificate"])
    assert post(client, "/cutting/certificates/verify", verify)["certificate_verified"]
    for field, value in (("objective", "whole_orders"), ("lexicographic_stage", "secondary_orders"),
                         ("direction", "minimize"), ("rules_sha256", "fake")):
        tampered = deepcopy(verify)
        tampered["certificate"][field] = value
        post(client, "/cutting/certificates/verify", tampered, status=422)
    committed = post(client, f"/plans/{plan_id}/commit", dict(dataset_id=d, plan_revision=revision,
        expected_remnant_versions={"NX-R73": 0}, owner_context="independent-hard-commitment"))
    # A current reservation changes the hash. Old evidence cannot silently certify it.
    post(client, "/cutting/certificates/verify", verify, status=422)
    reserved = client.get(route, params={"dataset_id": d}).json()
    assert reserved["report"]["feasible_area_mm2"] == 713
    current = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    reservation_id = committed["reservations"][0]["reservation_id"]
    post(client, "/remnants/NX-R73/consume", dict(dataset_id=d, expected_version=current["version"],
        reservation_id=reservation_id, reason="Independent consumed-plan proof boundary"))
    consumed = client.get(route, params={"dataset_id": d}).json()
    assert consumed["report"]["feasible_area_mm2"] is None
    assert not consumed["report"]["certified_area_optimal"]


def intent_action(plan):
    return dict(dataset_id=plan["dataset_id"], expected_version=plan["version"], customer_ref=plan["customer_ref"],
        operator=plan["operator"], expected_basket_version=plan["basket_version"])


def intent_confirm(client, plan, step, **extra):
    return post(client, f"/assistant/intent-plans/{plan['plan_id']}/confirm",
        intent_action(plan) | dict(step_id=step, human_confirmed=True, **extra))


def await_intent(client, plan):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        plan = post(client, f"/assistant/intent-plans/{plan['plan_id']}/preview",
            {k: v for k, v in intent_action(plan).items() if k != "expected_basket_version"})
        selected = next(s for s in plan["steps"] if s["operation"] == "joint_selection")
        if selected["status"] != "waiting":
            return plan, selected
        time.sleep(.1)
    pytest.fail("Tiny intent selection did not settle in 25s")


def test_D4_new_data_cancel_retry_joint_plan_foreign_reservation_blocks_apply(runtime):
    client, d, kb, _ = runtime
    plan = post(client, "/assistant/intent-plans", dict(dataset_id=d, customer_ref="exam-customer-73",
        operator="exam-manager-73", request_text="Two independent changed-price lines", goal="reserve", lines=[
            dict(line_id="NX-two", text="Two pieces", request=request(d, kb, 31, 23, 2)),
            dict(line_id="NX-three", text="Three pieces", request=request(d, kb, 21, 17, 3))]))
    plan = intent_confirm(client, plan, "create_basket")
    original_basket = plan["basket_id"]
    plan = intent_confirm(client, plan, "joint_selection")
    old_job = next(s for s in plan["steps"] if s["operation"] == "joint_selection")["result"]["job_id"]
    post(client, f"/jobs/{old_job}/cancel?dataset_id={d}", {})
    plan, selected = await_intent(client, plan)
    assert selected["status"] == "error", plan
    post(client, f"/assistant/intent-plans/{plan['plan_id']}/confirm",
        intent_action(plan) | dict(step_id="joint_selection", human_confirmed=True), status=409)
    plan = intent_confirm(client, plan, "joint_selection", retry_failed=True)
    selected = next(s for s in plan["steps"] if s["operation"] == "joint_selection")
    assert selected["result"]["job_id"] != old_job and old_job in selected["result"]["previous_job_ids"]
    plan, selected = await_intent(client, plan)
    assert selected["status"] == "completed"
    for operation in ("bind", "confirm"):
        plan = intent_confirm(client, plan, operation)
    assert plan["basket_id"] == original_basket
    before = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    assert before["status"] == "available"
    foreign = post(client, "/remnants/NX-R73/reserve", dict(dataset_id=d, expected_version=before["version"],
        owner_context="another-manager-real-reserve", material_id="clear-4", dimensions=dict(length_mm=41, width_mm=29)))
    post(client, f"/assistant/intent-plans/{plan['plan_id']}/confirm",
        intent_action(plan) | dict(step_id="reserve", human_confirmed=True), status=409)
    after = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    assert after["active_reservation_id"] == foreign["reservation"]["reservation_id"]
    basket = client.get(API + f"/baskets/{original_basket}", params={"dataset_id": d}).json()
    assert basket["reservation"] is None


def exact_integer_oracle(length, width, dimensions):
    """Separate small exhaustive packer; does not call product geometry or solver."""
    choices = []
    for w, h in dimensions:
        options = [None]
        for aw, ah in {(w, h), (h, w)}:
            options += [(x, y, aw, ah) for x in range(5, length - 5 - aw + 1)
                        for y in range(5, width - 5 - ah + 1)]
        choices.append(options)
    best = 0
    for rows in itertools.product(*choices):
        rectangles = [r for r in rows if r]
        if all(a[0] + a[2] + 3 <= b[0] or b[0] + b[2] + 3 <= a[0]
               or a[1] + a[3] + 3 <= b[1] or b[1] + b[3] + 3 <= a[1]
               for a, b in itertools.combinations(rectangles, 2)):
            best = max(best, sum(r[2] * r[3] for r in rectangles))
    return best


@pytest.mark.parametrize("length,width,dimensions", [(110, 110, [(100, 100), (100, 100)]),
    (14, 15, [(2, 2), (2, 2)]), (16, 15, [(3, 2), (2, 3), (1, 1)])])
def test_private_D04_rational_bound_encloses_independent_exact_oracle(length, width, dimensions):
    snapshot = Snapshot("NX-math-71", {"NX-material": MaterialSpec("NX-material", False, Decimal(1), "Synthetic", 4)},
        {"NX-sheet": RemnantSpec("NX-sheet", "NX-material", length, width, False)},
        {f"NX-part-{i}": PartSpec(f"NX-part-{i}", f"NX-order-{i}", "NX-material", w, h, False)
         for i, (w, h) in enumerate(dimensions)})
    data = input_from_snapshot(snapshot, config=SolverConfig(profile="quick", time_limit_seconds=1, minimum_free_remnants=0))
    certificate = create_certificate(data, seconds=.01)
    report = verify_certificate(data, certificate)
    exact = exact_integer_oracle(length, width, dimensions)
    assert exact * certificate.denominator <= certificate.upper_bound_numerator_mm2
    assert not report.certified_area_optimal and report.feasible_area_mm2 is None
    for change in (lambda c: c["columns"].pop(), lambda c: c.update(upper_bound_numerator_mm2=0),
                   lambda c: c.update(snapshot_sha256="tampered"), lambda c: c.update(rules_sha256="tampered")):
        mutated = deepcopy(certificate.model_dump(mode="json"))
        change(mutated)
        with pytest.raises(ValueError):
            verify_certificate(data, AreaCertificate.model_validate(mutated))
