"""Real changed-data imports: pinned geometry and explicit return of untouched reservations."""

import importlib.util
from copy import deepcopy
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("geometry_returns_http_helpers",
    Path(__file__).resolve().parents[1] / "next_acceptance" / "test_independent_workflows.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
runtime = h.runtime
post = h.post
API = "/api/v1"


@pytest.mark.parametrize("rotated", [False, True])
def test_shape_uses_accepted_facts_not_latest_revised_quote(runtime, rotated):
    client, d, kb, _ = runtime
    sheet = h.ordered(client, d, kb, "NX-R73", 40, 30)
    body = dict(dataset_id=d, subject_type="order", subject_id=sheet["order_id"], expected_version=sheet["version"],
        execution_ref="new", execution_version=1, operator="Synthetic actual operator", note="Explicit observed dimensions")
    template = post(client, "/cutting/execution-template", body)
    pinned_quote = sheet["facts"]["quote"]
    post(client, f"/quotes/{pinned_quote['quote_id']}/revise", dict(dataset_id=d, expected_revision=pinned_quote["revision"],
        changes=dict(dimensions=dict(length_mm=60, width_mm=20))))
    parts, placements = deepcopy(template["parts"]), deepcopy(template["placements"])
    parts[0]["dimensions"] = dict(length_mm=30 if rotated else 60, width_mm=40 if rotated else 20)
    placements[0]["rot"] = 1 if rotated else 0
    execution = post(client, "/cutting/executions", body | dict(parts=parts, placements=placements))
    body |= {k: execution[k] for k in ("execution_ref", "execution_version")}
    assessed = post(client, "/material-use/preview", body)
    assert bool(assessed["requested_geometry_difference_part_ids"]) is not rotated
    if not rotated:
        post(client, "/material-use", body, status=422)
        body["discrepancy_reason"] = "Actual shape differs from accepted order, despite equal area"
    receipt = post(client, "/material-use", body)["receipt"]
    assert receipt["assessment"]["planned_area_mm2"] == receipt["assessment"]["actual_area_mm2"] == 1200


def two_piece_execution(client, d, kb):
    response = client.patch(API + "/remnants/NX-R73/measurement", json=dict(dataset_id=d, expected_version=0,
        dimensions=dict(length_mm=180, width_mm=120), reason="Synthetic two-sheet setup"))
    assert response.status_code == 200, response.text
    post(client, "/remnants", dict(dataset_id=d, material_id="clear-4", dimensions=dict(length_mm=180, width_mm=120),
        defect=False, location_raw="Synthetic second untouched sheet", remnant_id="NX-R74"))
    request = h.request(d, kb, 150, 90, 2)
    quote = post(client, "/quotes", request)
    quote = post(client, f"/quotes/{quote['quote_id']}/confirm", dict(dataset_id=d, expected_revision=quote["revision"], confirmed_by="operator"))
    basket = post(client, "/baskets", dict(dataset_id=d, customer_ref="exam-customer-73", request_text="Two ordered parts",
        lines=[dict(line_id="line-two", text="Two 150x90 parts", request=request)]))
    binding = dict(dataset_id=d, expected_version=basket["version"], operator="operator",
        lines=[dict(line_id="line-two", quote_id=quote["quote_id"], quote_revision=quote["revision"])])
    selection = h.wait_job(client, post(client, f"/baskets/{basket['basket_id']}/selection", binding))["result"]
    basket = post(client, f"/baskets/{basket['basket_id']}/bind", binding | dict(selection_ref=selection["selection_ref"], selection_version=1))
    for operation in ("confirm", "reserve", "warehouse-check", "handover"):
        basket = post(client, f"/baskets/{basket['basket_id']}/{operation}", dict(dataset_id=d, expected_version=basket["version"], operator="operator", note="Actual warehouse confirmation"))
    body = dict(dataset_id=d, subject_type="basket", subject_id=basket["basket_id"], expected_version=basket["version"],
        execution_ref="new", execution_version=1, operator="Synthetic warehouse operator", note="Only first sheet physically used",
        discrepancy_reason="Actual smaller shapes; second reserved sheet remained untouched")
    template = post(client, "/cutting/execution-template", body)
    parts, placements = deepcopy(template["parts"]), deepcopy(template["placements"])
    used = placements[0]["remnant_id"]
    unused = next(rid for rid in basket["reservation"]["remnant_versions"] if rid != used)
    for index, part in enumerate(parts):
        part["dimensions"] = dict(length_mm=70, width_mm=40)
        placements[index] |= dict(remnant_id=used, x_mm=5 + index * 73, y_mm=5, rot=0)
    execution = post(client, "/cutting/executions", body | dict(parts=parts, placements=placements))
    body |= {k: execution[k] for k in ("execution_ref", "execution_version")}
    return body, used, unused


def test_explicit_untouched_return_and_children_are_one_atomic_partition(runtime):
    client, d, kb, _ = runtime
    body, used, unused = two_piece_execution(client, d, kb)
    output = dict(remnant_id="actual-child", dimensions=dict(length_mm=100, width_mm=40), x_mm=0, y_mm=60, location_raw="Actual child rack")
    invalid = client.post(API + f"/cutting/executions/{body['execution_ref']}/production", json=dict(dataset_id=d,
        expected_version=1, programs=[], output_sets=[dict(remnant_id=unused, children=[output])],
        operator="operator", note="Cannot return and create material from the same untouched parent"), headers={"Idempotency-Key": "invalid-unused-output"})
    assert invalid.status_code == 422 and invalid.json()["code"] == "UNUSED_PARENT_OUTPUTS"
    attached = post(client, f"/cutting/executions/{body['execution_ref']}/production", dict(dataset_id=d,
        expected_version=1, programs=[], output_sets=[dict(remnant_id=used, children=[output])],
        operator="operator", note="Actual physical outputs confirmed"))
    body |= {k: attached[k] for k in ("execution_ref", "execution_version")}
    assessment = post(client, "/material-use/preview", body)
    assert assessment["unused_remnant_ids"] == [unused]
    post(client, "/material-use", body, status=422)
    body |= dict(return_untouched_remnants=[unused], untouched_return_confirmed=True)
    usage = post(client, "/material-use", body)
    receipt = usage["receipt"]
    assert receipt["reservation_state"] == "consumed_with_returns" and receipt["released_unused_remnant_ids"] == [unused]
    assert set(receipt["post_remnant_versions"]) == {used, unused}
    available = client.get(API + f"/remnants/{unused}", params={"dataset_id": d}).json()
    assert available["status"] == "available"
    assert client.get(API + f"/remnants/{used}", params={"dataset_id": d}).json()["status"] == "consumed"
    assert client.get(API + "/remnants/actual-child", params={"dataset_id": d}).json()["status"] == "available"
    post(client, f"/remnants/{unused}/reserve", dict(dataset_id=d, expected_version=available["version"], owner_context="second-manager",
        material_id="clear-4", dimensions=dict(length_mm=20, width_mm=20)))
    assert post(client, "/material-use", body) == usage
    assert client.get(API + f"/remnants/{unused}", params={"dataset_id": d}).json()["status"] == "reserved"
