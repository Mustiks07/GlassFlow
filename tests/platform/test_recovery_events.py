"""Actual order/reservation/U06 graph: report changes without rewriting physical history."""

import importlib.util
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from glassflow.core.models import MaterialUseRow
from glassflow.main import create_app
from glassflow.modules.cutting.models import CutRemnant

spec = importlib.util.spec_from_file_location("recovery_http_helpers",
    Path(__file__).resolve().parents[1] / "integration" / "test_runtime.py")
rt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rt)


@pytest.fixture
def runtime(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        client.get("/api/v1/session")
        source = rt.post(client, "/datasets/demo")
        workspace = rt.post(client, f"/datasets/{source['dataset_id']}/working-copy", {})
        d = workspace["dataset_id"]
        quote, _ = rt.quote(client, d)
        rid = quote["candidate_refs"][0]["remnant_id"]
        sheet = rt.order(client, d, quote, rid)
        sheet = rt.action(client, sheet, "confirm")
        sheet = rt.action(client, sheet, "reserve")
        yield client, d, rid, sheet


def test_measurement_invalidates_only_dependants_and_keeps_reservation(runtime):
    client, d, rid, sheet = runtime
    another = rt.post(client, "/order-sheets", dict(dataset_id=d, customer_ref="another", request_text="Untouched draft"))
    before = client.get(f"/api/v1/remnants/{rid}", params=dict(dataset_id=d)).json()
    body = dict(dataset_id=d, event_kind="measurement", remnant_id=rid, expected_remnant_version=before["version"],
        dimensions=dict(length_mm=100, width_mm=100), operator="test-warehouse", note="Synthetic measured correction",
        human_confirmed=True, measurement_interval=dict(low=dict(length_mm=90, width_mm=95),
            high=dict(length_mm=110, width_mm=105), operator_basis="Synthetic confirmed interval"))
    result = rt.post(client, "/recovery/events", body, key="measurement-event")
    assert result["domain_change_applied"] and not result["hold_active"]
    assert result["before_inventory_version"] != result["after_inventory_version"]
    assert result["interval_impact"] is not None
    assert [r["subject_id"] for r in result["dependencies"]] == [sheet["order_id"]]
    assert result["dependencies"][0]["state_after"] == "stale"
    assert rt.post(client, "/recovery/events", body, key="measurement-event") == result
    after = client.get(f"/api/v1/remnants/{rid}", params=dict(dataset_id=d)).json()
    assert after["status"] == "reserved" and after["active_reservation_id"] == before["active_reservation_id"]
    untouched = client.get(f"/api/v1/order-sheets/{another['order_id']}", params=dict(dataset_id=d)).json()
    assert untouched["version"] == another["version"]
    assert client.post("/api/v1/recovery/events", json=body, headers={"Idempotency-Key": "stale-event"}).status_code == 409


def test_reserved_unavailable_hold_blocks_consumption_and_requires_owner_release(runtime):
    client, d, rid, sheet = runtime
    sheet = rt.action(client, sheet, "warehouse-check")
    sheet = rt.action(client, sheet, "handover")
    before = client.get(f"/api/v1/remnants/{rid}", params=dict(dataset_id=d)).json()
    body = dict(dataset_id=d, event_kind="unavailable", remnant_id=rid,
        expected_remnant_version=before["version"], operator="test-warehouse", note="Synthetic absence report", human_confirmed=True)
    event = rt.post(client, "/recovery/events", body)
    assert event["status"] == "needs_human" and event["hold_active"]
    assert not event["domain_change_applied"]
    assert event["dependencies"][0]["immutable"]
    assert event["dependencies"][0]["state_after"] == "handed_over"
    with client.app.state.session_factory() as session:
        raw = session.scalar(select(CutRemnant).where(CutRemnant.dataset_id == d, CutRemnant.remnant_id == rid))
        assert raw.status == "reserved"  # No silent release of someone else's allocation.
    preview = client.post("/api/v1/material-use/preview", json=dict(dataset_id=d, subject_type="order",
        subject_id=sheet["order_id"], expected_version=sheet["version"], operator="test", execution_ref="test", execution_version=1))
    assert preview.status_code == 409 and preview.json()["code"] == "RECOVERY_HOLD"
    unchanged = client.get(f"/api/v1/order-sheets/{sheet['order_id']}", params=dict(dataset_id=d)).json()
    assert unchanged == sheet
    with client.app.state.session_factory() as session:
        assert session.scalar(select(MaterialUseRow).where(MaterialUseRow.dataset_id == d)) is None
    # Handed-over commitments cannot be released by this recovery screen.
    released = client.post(f"/api/v1/order-sheets/{sheet['order_id']}/release", json=dict(dataset_id=d,
        expected_version=sheet["version"], operator="test", note="Explicit operator request"), headers={"Idempotency-Key": "release"})
    assert released.status_code == 409
    resolution = client.post(f"/api/v1/recovery/events/{event['event_id']}/resolve-hold", json=dict(dataset_id=d,
        expected_version=0, expected_remnant_version=before["version"], operator="test", note="No override", human_confirmed=True),
        headers={"Idempotency-Key": "resolve-blocked"})
    assert resolution.status_code == 409


def test_owner_release_then_resolve_hold_applies_confirmed_defect(runtime):
    client, d, rid, sheet = runtime
    piece = client.get(f"/api/v1/remnants/{rid}", params=dict(dataset_id=d)).json()
    event = rt.post(client, "/recovery/events", dict(dataset_id=d, event_kind="defect", remnant_id=rid,
        expected_remnant_version=piece["version"], operator="test", note="Synthetic observed defect", human_confirmed=True))
    assert event["hold_active"]
    sheet = client.get(f"/api/v1/order-sheets/{sheet['order_id']}", params=dict(dataset_id=d)).json()
    rt.action(client, sheet, "release")
    piece = client.get(f"/api/v1/remnants/{rid}", params=dict(dataset_id=d)).json()
    assert piece["status"] == "withdrawn"  # Raw release does not bypass the hold.
    result = rt.post(client, f"/recovery/events/{event['event_id']}/resolve-hold", dict(dataset_id=d,
        expected_version=event["version"], expected_remnant_version=piece["version"], operator="test",
        note="Owner released; physical defect confirmed", human_confirmed=True))
    assert result["domain_change_applied"] and not result["hold_active"]
    piece = client.get(f"/api/v1/remnants/{rid}", params=dict(dataset_id=d)).json()
    assert piece["defect"] and piece["status"] == "available"


def test_recovery_uses_real_scenario_worker_then_canonical_confirm_and_semantic_retry(runtime):
    client, d, _, sheet = runtime
    event = rt.post(client, "/recovery/events", dict(dataset_id=d, event_kind="recheck", operator="test",
        note="Recheck current commitments", human_confirmed=True))
    request = dict(dataset_id=d, expected_version=event["version"], operator="test", note="Preview full alternatives",
        human_confirmed=True, scenario=dict(dataset_id=d, strategies=["max_area", "min_changes"],
            config=dict(profile="quick", time_limit_seconds=2, workers=1, minimum_free_remnants=5)))
    event = rt.post(client, f"/recovery/events/{event['event_id']}/solve", request, key="repair-start")
    assert event["status"] == "repairing" and event["repair_job_id"]
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        event = client.get(f"/api/v1/recovery/events/{event['event_id']}", params=dict(dataset_id=d)).json()
        if event["status"] != "repairing":
            break
        time.sleep(.1)
    assert event["status"] == "proposed", event
    scenario = client.get(f"/api/v1/cutting/scenarios/{event['scenario_id']}", params=dict(dataset_id=d)).json()
    candidate = next(c for c in scenario["alternatives"] if c["plan"])
    used = {p["remnant_id"] for p in candidate["plan"]["placements"] if p["remnant_id"] != "NEW"}
    body = dict(dataset_id=d, expected_version=event["version"], scenario_id=event["scenario_id"],
        scenario_version=scenario["version"], candidate_id=candidate["candidate_id"],
        expected_remnant_versions={rid: scenario["snapshot"]["remnant_versions"][rid] for rid in used},
        owner_context="test-recovery-portfolio", operator="test", note="Explicit plan choice", human_confirmed=True)
    result = rt.post(client, f"/recovery/events/{event['event_id']}/confirm", body, key="repair-confirm")
    assert result["selected_candidate_id"] == candidate["candidate_id"]
    # The selected commitment remains valid. A change in other suggestions
    # is discovery information and must not stale this unchanged order.
    assert result["status"] == "resolved"
    assert next(r for r in result["dependencies"] if r["subject_id"] == sheet["order_id"])["state_after"] == "confirmed"
    current = client.get(f"/api/v1/order-sheets/{sheet['order_id']}", params={"dataset_id": d}).json()
    assert current["quote_state"] == "confirmed"
    assert current["reservation"] == sheet["reservation"]
    assert current["facts"]["remnant"] == sheet["facts"]["remnant"]
    assert rt.post(client, f"/recovery/events/{event['event_id']}/confirm", body, key="new-http-key") == result
    assert scenario["baseline"]["metrics"]["invalid"] == 0
