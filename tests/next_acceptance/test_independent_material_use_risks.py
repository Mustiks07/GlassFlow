"""Two additional U06 concerns independently reproduced through real imported services."""

import importlib.util
from copy import deepcopy
from pathlib import Path

spec = importlib.util.spec_from_file_location("independent_material_helpers", Path(__file__).with_name("test_independent_workflows.py"))
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
runtime = h.runtime
post = h.post
API = "/api/v1"


def test_equal_area_wrong_shape_requires_explicit_discrepancy_reason(runtime):
    client, d, kb, _ = runtime
    sheet = h.ordered(client, d, kb, "NX-R73", 40, 30)
    body = dict(dataset_id=d, subject_type="order", subject_id=sheet["order_id"], expected_version=sheet["version"],
        execution_ref="equal-area-different-shape", execution_version=1, operator="exam-warehouse", note="Actual operator record", discrepancy_reason="")
    template = post(client, "/cutting/execution-template", body)
    parts = deepcopy(template["parts"])
    assert len(parts) == 1
    parts[0]["dimensions"] = dict(length_mm=60, width_mm=20)  # Same 1200mm²; genuinely different shape, not a rotation.
    recorded = client.post(API + "/cutting/executions", json=body | dict(parts=parts, placements=template["placements"]),
        headers={"Idempotency-Key": "record-wrong-shape"})
    if recorded.status_code in {409, 422}:
        assert any(word in recorded.json()["code"] for word in ("DISCREPANCY", "DIMENSION", "PARTS_MISMATCH")), recorded.text
        return  # Rejecting the unexplained deviation at the earlier boundary is also safe.
    assert recorded.status_code == 200, recorded.text
    execution = recorded.json()
    body |= {k: execution[k] for k in ("execution_ref", "execution_version")}
    preview = post(client, "/material-use/preview", body)
    assert preview["planned_area_mm2"] == preview["actual_area_mm2"] == 1200
    response = client.post(API + "/material-use", json=body, headers={"Idempotency-Key": "same-area-no-reason"})
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "MATERIAL_DISCREPANCY_REASON_REQUIRED"


def test_basket_actual_uses_one_of_two_reserved_pieces_never_consumes_untouched_piece(runtime):
    client, d, kb, _ = runtime
    changed = client.patch(API + "/remnants/NX-R73/measurement", json=dict(dataset_id=d, expected_version=0,
        dimensions=dict(length_mm=180, width_mm=120), reason="Independent two-sheet setup"))
    assert changed.status_code == 200, changed.text
    added = post(client, "/remnants", dict(dataset_id=d, material_id="clear-4", dimensions=dict(length_mm=180, width_mm=120),
        defect=False, location_raw="NX second uncut piece", remnant_id="NX-R74"))
    assert added["remnant_id"] == "NX-R74"
    request = h.request(d, kb, 150, 90, 2)
    quote = post(client, "/quotes", request)
    quote = post(client, f"/quotes/{quote['quote_id']}/confirm", dict(dataset_id=d,
        expected_revision=quote["revision"], confirmed_by="exam-manager-73"))
    basket = post(client, "/baskets", dict(dataset_id=d, customer_ref="exam-customer-73", request_text="Two pieces require two sheets",
        lines=[dict(line_id="two-real-parts", text="Two 150x90 parts", request=request)]))
    binding = dict(dataset_id=d, expected_version=basket["version"], operator="exam-manager-73",
        lines=[dict(line_id="two-real-parts", quote_id=quote["quote_id"], quote_revision=quote["revision"])])
    job = post(client, f"/baskets/{basket['basket_id']}/selection", binding)
    selection = h.wait_job(client, job)["result"]
    basket = post(client, f"/baskets/{basket['basket_id']}/bind", binding | dict(selection_ref=selection["selection_ref"],
        selection_version=selection["selection_version"]))
    for action in ("confirm", "reserve", "warehouse-check", "handover"):
        basket = post(client, f"/baskets/{basket['basket_id']}/{action}", dict(dataset_id=d,
            expected_version=basket["version"], operator="exam-manager-73", note="Independent physical warehouse check"))
    assert len(basket["reservation"]["remnant_versions"]) == 2
    body = dict(dataset_id=d, subject_type="basket", subject_id=basket["basket_id"], expected_version=basket["version"],
        execution_ref="actual-one-of-two-pieces", execution_version=1, operator="exam-warehouse", note="Only first physical piece used",
        discrepancy_reason="Actual parts are smaller; second reserved piece remained untouched")
    template = post(client, "/cutting/execution-template", body)
    parts = deepcopy(template["parts"])
    placements = deepcopy(template["placements"])
    assert len(parts) == len(placements) == 2
    used = placements[0]["remnant_id"]
    unused = next(rid for rid in basket["reservation"]["remnant_versions"] if rid != used)
    for index, part in enumerate(parts):
        part["dimensions"] = dict(length_mm=70, width_mm=40)
        placements[index] |= dict(remnant_id=used, x_mm=5 + index * 73, y_mm=5, rot=0)
    recorded = client.post(API + "/cutting/executions", json=body | dict(parts=parts, placements=placements),
        headers={"Idempotency-Key": "record-one-of-two"})
    if recorded.status_code in {409, 422}:
        assert any(word in recorded.json()["code"] for word in ("SCOPE", "UNUSED", "PARENT")), recorded.text
        untouched = client.get(API + f"/remnants/{unused}", params={"dataset_id": d}).json()
        assert untouched["status"] != "consumed"
        return  # Rejecting the unmatched physical parent scope before saving execution is valid.
    assert recorded.status_code == 200, recorded.text
    execution = recorded.json()
    body |= {k: execution[k] for k in ("execution_ref", "execution_version")}
    confirmed = client.post(API + "/material-use", json=body, headers={"Idempotency-Key": "use-one-of-two"})
    assert confirmed.status_code in {200, 409, 422}, confirmed.text
    untouched = client.get(API + f"/remnants/{unused}", params={"dataset_id": d}).json()
    assert untouched["status"] != "consumed", (
        f"Actual placements use only {used}, but untouched reserved piece {unused} was also consumed; "
        f"confirmation HTTP {confirmed.status_code}: {confirmed.text}")
