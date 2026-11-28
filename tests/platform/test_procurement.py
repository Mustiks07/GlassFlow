"""NEW uses confirmed catalog facts; receiving is distinct and semantically deduplicated."""

from concurrent.futures import ThreadPoolExecutor

import test_economic_projections as economics_tests

from glassflow.modules.cutting.service import CuttingService

client = economics_tests.client
projection_request = economics_tests.projection_request
post = economics_tests.post


def request(client, body):
    _, dataset_id, plan_id, revision = body["final_ref"].split(":")
    need = client.get(f"/api/v1/plans/{plan_id}/new-requirements", params=dict(dataset_id=dataset_id, revision=int(revision))).json()
    return dict(dataset_id=dataset_id, plan_id=plan_id, revision=int(revision), catalog_version=0,
                inventory_version=need["inventory_version"]), need


def put_catalog(client, req, formats):
    response = client.put("/api/v1/procurement/catalog", json=dict(dataset_id=req["dataset_id"], expected_version=0,
        operator="test-operator", human_confirmed=True, formats=formats), headers={"Idempotency-Key": "catalog"})
    assert response.status_code == 200, response.text
    return response.json()


def test_missing_catalog_is_not_invented_and_receipt_cannot_double_inventory(client, projection_request):
    req, need = request(client, projection_request)
    assert need["rows"]
    empty = post(client, "/procurement/plans", req, "missing")
    assert empty["status"] == "needs_data" and empty["total_sheet_price_tg"] is None
    assert not empty["sheets"] and empty["unresolved_part_ids"]
    assert empty["official_coverage_delta"] == 0 and empty["supplier_order_sent"] is False
    # Deliberately synthetic, operator-confirmed catalogue facts for API regression.
    with client.app.state.session_factory() as session:
        snapshot = CuttingService(session).load_snapshot(req["dataset_id"])
    row = next(r for r in need["rows"] if not snapshot.is_tempered(r["material_id"]))
    fmt = dict(format_id="test-confirmed-format", material_id=row["material_id"],
        dimensions=dict(length_mm=10000, width_mm=10000), evidence_basis="Synthetic confirmed format test")
    current = put_catalog(client, req, [fmt])
    req["catalog_version"] = current["version"]
    proposal = post(client, "/procurement/plans", req, "with-format")
    assert proposal["sheets"] and proposal["total_sheet_price_tg"] is None
    assert all(s["format"]["price_per_sheet_tg"] is None for s in proposal["sheets"])
    assert all(s["proposed_remaining_area_mm2"] >= 0 for s in proposal["sheets"])
    d = req["dataset_id"]
    stock_before = client.get(f"/api/v1/datasets/{d}/remnants").json()["total"]
    receipt = dict(dataset_id=d, expected_version=0, receipt_ref="delivery-test", operator="test-warehouse",
        human_confirmed_received=True, location_raw="Test receiving bay", note="Synthetic receipt regression",
        sheet_ids=[proposal["sheets"][0]["sheet_id"]], human_confirmed_inspection=True,
        inspections=[dict(sheet_id=proposal["sheets"][0]["sheet_id"], material_id=row["material_id"],
            dimensions=dict(length_mm=9999, width_mm=10000), defect=True)])
    url = f"/procurement/plans/{proposal['procurement_id']}/receive"
    results = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for response in pool.map(lambda key: client.post("/api/v1" + url,
                json=receipt, headers={"Idempotency-Key": key}), ["receive-a", "receive-b"]):
            assert response.status_code == 200, response.text
            results.append(response.json())
    assert results[0] == results[1]
    assert all(not r["original"] and r["origin"] == "working" for r in results[0]["remnants"])
    assert results[0]["remnants"][0]["defect"] is True
    assert results[0]["remnants"][0]["dimensions"]["length_mm"] == 9999
    assert results[0]["warnings"]
    stock_after = client.get(f"/api/v1/datasets/{d}/remnants").json()["total"]
    assert stock_after == stock_before + 1
    updated = client.get(f"/api/v1/procurement/plans/{proposal['procurement_id']}", params=dict(dataset_id=d)).json()
    duplicate = client.post("/api/v1" + url, json=receipt | dict(expected_version=updated["version"], receipt_ref="another-delivery"),
        headers={"Idempotency-Key": "new-ref"})
    assert duplicate.status_code == 409 and duplicate.json()["code"] == "SHEET_ALREADY_RECEIVED"
    stale = client.post("/api/v1/procurement/plans", json=req, headers={"Idempotency-Key": "stale-stock"})
    assert stale.status_code == 409


def test_format_price_needs_own_evidence_and_catalog_version(client, projection_request):
    req, need = request(client, projection_request)
    fmt = dict(format_id="test-format", material_id=need["rows"][0]["material_id"],
        dimensions=dict(length_mm=3000, width_mm=2000), evidence_basis="Synthetic catalog", price_per_sheet_tg="100")
    body = dict(dataset_id=req["dataset_id"], expected_version=0, operator="test", human_confirmed=True, formats=[fmt])
    bad = client.put("/api/v1/procurement/catalog", json=body, headers={"Idempotency-Key": "without-price-basis"})
    assert bad.status_code == 422
    fmt["price_basis"] = "Synthetic price per whole sheet, not area rate"
    catalog = put_catalog(client, req, [fmt])
    assert catalog["version"] == 1
    stale = client.post("/api/v1/procurement/plans", json=req, headers={"Idempotency-Key": "old-catalog"})
    assert stale.status_code == 409
    response = client.put("/api/v1/procurement/catalog", json=body, headers={"Idempotency-Key": "stale-edit"})
    assert response.status_code == 409
