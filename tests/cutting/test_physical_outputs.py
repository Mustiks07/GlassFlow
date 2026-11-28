"""HTTP/SQLite regressions for F0. Synthetic dimensions are not contest acceptance data."""

import importlib.util
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from glassflow.main import create_app
from glassflow.modules.cutting.models import CutRemnant

from .conftest import make_snapshot, register

API = "/api/v1"


def consume_parent(app, client):
    register(app, "physical", make_snapshot([("parent", "clear-4", 600, 400, False)], []))
    reserve = client.post(f"{API}/remnants/parent/reserve", json={"dataset_id": "physical",
        "expected_version": 0, "owner_context": "physical-operator", "material_id": "clear-4",
        "dimensions": {"length_mm": 100, "width_mm": 100}})
    assert reserve.status_code == 200, reserve.text
    consume = client.post(f"{API}/remnants/parent/consume", json={"dataset_id": "physical",
        "expected_version": 1, "reservation_id": reserve.json()["reservation"]["reservation_id"]})
    assert consume.status_code == 200, consume.text


def child(rid="child", length=100, width=80, x=300, y=200):
    return {"remnant_id": rid, "dimensions": {"length_mm": length, "width_mm": width},
            "location_raw": "Стеллаж B", "x_mm": x, "y_mm": y}


def outputs(client, children, version=2, key=None, **extra):
    return client.post(f"{API}/remnants/parent/children", headers={"Idempotency-Key": key} if key else {},
        json={"dataset_id": "physical", "expected_version": version, "children": children, **extra})


@pytest.mark.parametrize("children,code", [
    ([child("a", 600, 400, 0, 0), child("b", 600, 400, 0, 0)], "MATERIAL_BALANCE_EXCEEDED"),
    ([child("a", 550, 450, 0, 0)], "MATERIAL_BALANCE_EXCEEDED"),
    ([child("a", 500, 410, 0, 0)], "CHILD_TOO_LARGE"),
    ([child("a", 100, 100, 550, 0)], "CHILD_OUT_OF_BOUNDS"),
    ([child("a", 100, 100, 10, 10), child("b", 100, 100, 20, 20)], "OUTPUT_OVERLAP"),
])
def test_invalid_outputs_never_create_material(app_client, children, code):
    app, client = app_client
    consume_parent(app, client)
    response = outputs(client, children)
    assert response.status_code == 422, response.text
    assert response.json()["code"] == code
    page = client.get(f"{API}/datasets/physical/remnants").json()
    assert page["total"] == 1
    assert page["items"][0]["version"] == 2


def test_unverified_outputs_quarantined_semantic_repeat_and_restart(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        client.get(f"{API}/health")
        consume_parent(app, client)
        first = outputs(client, [child()], key="first")
        assert first.status_code == 200, first.text
        assert first.json()["children"][0]["status"] == "withdrawn"
        assert first.json()["remnant"]["version"] == 3
        history = client.get(f"{API}/cutting/events", params={"dataset_id": "physical", "object_id": "parent"})
        assert history.status_code == 200, history.text
        assert history.json()[-1]["details"]["balance"]["parent_area_mm2"] == 240000
        assert outputs(client, [child()], key="first").json() == first.json()
        assert outputs(client, [child("renamed")], key="different").status_code == 409
        assert outputs(client, [child("renamed")], version=3, key="fresh-version").json()["code"] == "OUTPUTS_ALREADY_RECORDED"
        restore = client.post(f"{API}/remnants/child/restore", json={"dataset_id": "physical", "expected_version": 0})
        assert restore.status_code == 409 and restore.json()["code"] == "CHILD_GEOMETRY_UNVERIFIED"
    with TestClient(create_app(tmp_path, testing=True)) as client:
        client.get(f"{API}/health")
        assert outputs(client, [child("after-restart")], version=3).status_code == 409
        audit = client.get(f"{API}/cutting/material-balance-audit", params={"dataset_id": "physical"}).json()
        assert audit["read_only"] and audit["parents"][0]["unverified_children"] == ["child"]


def test_output_set_concurrency_and_partial_write_rollback(app_client):
    app, client = app_client
    consume_parent(app, client)
    # The second external ID already exists. Both the first insertion and CAS must roll back.
    failed = outputs(client, [child("first"), child("parent", 100, 80, 450, 200)])
    assert failed.status_code == 409
    assert client.get(f"{API}/datasets/physical/remnants").json()["total"] == 1
    assert client.get(f"{API}/remnants/parent", params={"dataset_id": "physical"}).json()["version"] == 2
    barrier = threading.Barrier(2)
    results = []

    def send(rid):
        barrier.wait()
        results.append(outputs(client, [child(rid)], key=rid))

    threads = [threading.Thread(target=send, args=(rid,)) for rid in ("race-a", "race-b")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(response.status_code for response in results) == [200, 409]
    assert client.get(f"{API}/datasets/physical/remnants").json()["total"] == 2


def test_legacy_children_are_not_available_or_silently_deleted(app_client):
    app, client = app_client
    consume_parent(app, client)
    from glassflow.modules.cutting.service import CuttingService
    from glassflow.modules.cutting.uow import write_transaction

    with write_transaction(app.state.session_factory) as session:
        service = CuttingService(session)
        parent = service._remnant_row("physical", "parent")
        session.add(CutRemnant(id="legacy-id", dataset_id="physical", remnant_id="legacy",
            material_id="clear-4", length_mm=600, width_mm=400, age_days=10, defect=False,
            location_raw="Legacy", status="available", version=0, origin="child", original=False,
            parent_id=parent.id, created_at=parent.created_at, updated_at=parent.updated_at))
    piece = client.get(f"{API}/remnants/legacy", params={"dataset_id": "physical"}).json()
    assert piece["status"] == "withdrawn" and "проверки" in piece["status_reason"]
    assert outputs(client, [child()], version=2).json()["code"] == "OUTPUTS_ALREADY_RECORDED"
    with app.state.session_factory() as session:
        legacy = session.scalar(select(CutRemnant).where(CutRemnant.id == "legacy-id"))
        assert legacy.status == "available"  # Read-only availability quarantine preserves the historical row.
    assert client.get(f"{API}/datasets/physical/remnants", params={"status": "available"}).json()["total"] == 0
    withdrawn = client.get(f"{API}/datasets/physical/remnants", params={"status": "withdrawn", "limit": 1}).json()
    assert withdrawn["total"] == 1 and withdrawn["items"][0]["remnant_id"] == "legacy"


def test_legacy_ancestor_cannot_launder_grandchild_geometry(app_client):
    app, client = app_client
    consume_parent(app, client)
    from glassflow.modules.cutting.service import CuttingService
    from glassflow.modules.cutting.uow import write_transaction

    with write_transaction(app.state.session_factory) as session:
        service = CuttingService(session)
        parent = service._remnant_row("physical", "parent")
        for rid, pid, state in (("bad-ancestor", parent.id, "consumed"), ("grandchild", "bad-ancestor", "available")):
            session.add(CutRemnant(id=rid, dataset_id="physical", remnant_id=rid,
                material_id="clear-4", length_mm=100, width_mm=80, age_days=10, defect=False,
                location_raw="Legacy", status=state, version=0, origin="child", original=False,
                parent_id=pid, created_at=parent.created_at, updated_at=parent.updated_at))
            session.flush()
        # Even a locally verified child's output evidence cannot repair the
        # missing physical evidence of the consumed ancestor.
        service._audit("physical", "remnant.children_recorded", "remnant", "bad-ancestor", 0, 1,
            {"geometry_verified": True, "outputs": [{"internal_id": "grandchild", "length_mm": 100, "width_mm": 80}]})
    grandchild = client.get(f"{API}/remnants/grandchild", params={"dataset_id": "physical"}).json()
    assert grandchild["status"] == "withdrawn"
    response = client.post(f"{API}/remnants/bad-ancestor/children", json={"dataset_id": "physical",
        "expected_version": 0, "children": [child("new-grandchild")], "execution_ref": "historical"})
    assert response.status_code == 409 and response.json()["code"] == "CHILD_LINEAGE_UNVERIFIED"


@pytest.mark.parametrize("draft_first", [False, True, "legacy"])
def test_confirmed_runtime_execution_excludes_manufactured_geometry(tmp_path, draft_first):
    """Real imported KB, quote/order/reserve/U06; no synthetic domain adapters."""
    # `tests` is not a distributable package. Load the existing real-runtime
    # helper module by its repository-relative file, independent of PYTHONPATH
    # and third-party packages also named `tests`.
    specification = importlib.util.spec_from_file_location("glassflow_runtime_http_helpers",
        Path(__file__).resolve().parents[1] / "integration" / "test_runtime.py")
    runtime_helpers = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(runtime_helpers)
    action, complete_use, order, post, quote = (getattr(runtime_helpers, name)
        for name in ("action", "complete_use", "order", "post", "quote"))

    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        client.get(f"{API}/session")
        source = post(client, "/datasets/demo")
        workspace = post(client, f"/datasets/{source['dataset_id']}/working-copy", {})
        dataset = workspace["dataset_id"]
        q, _ = quote(client, dataset)
        rid = q["candidate_refs"][0]["remnant_id"]
        subject = order(client, dataset, q, rid)
        for operation in ("confirm", "reserve", "warehouse-check", "handover"):
            subject = action(client, subject, operation)
        usage = complete_use(client, subject, "order")
        execution = usage["receipt"]["assessment"]
        parent = client.get(f"{API}/remnants/{rid}", params={"dataset_id": dataset}).json()
        body = {"dataset_id": dataset, "expected_version": parent["version"],
            "execution_ref": execution["execution_ref"], "execution_version": execution["execution_version"],
            "operator": "runtime-warehouse", "children": [child("over-part", 10, 10, 10, 10)]}
        overlap = client.post(f"{API}/remnants/{rid}/children", json=body)
        assert overlap.status_code == 422 and overlap.json()["code"] == "OUTPUT_OVERLAP", overlap.text
        oversized = client.post(f"{API}/remnants/{rid}/children", json={**body, "children": [
            child("entire-parent", parent["dimensions"]["length_mm"], parent["dimensions"]["width_mm"], 0, 0)]})
        assert oversized.status_code == 422 and oversized.json()["code"] == "MATERIAL_BALANCE_EXCEEDED"
        unconfirmed = client.post(f"{API}/remnants/{rid}/children", json={**body, "execution_ref": "unconfirmed"})
        assert unconfirmed.status_code == 409 and unconfirmed.json()["code"] == "EXECUTION_NOT_CONFIRMED"
        # Actual parts have the official five millimetre margin. A small physical
        # edge output is synthetic, but its geometry is independently disjoint.
        body["children"] = [child("physical-edge", 4, 4, 0, 0)]
        route = f"{API}/remnants/{rid}/children"
        if draft_first:
            draft = client.post(route, json={**body, "execution_ref": None, "execution_version": None})
            assert draft.status_code == 200 and draft.json()["children"][0]["status"] == "withdrawn"
            if draft_first == "legacy":
                from glassflow.modules.cutting.uow import write_transaction
                with write_transaction(app.state.session_factory) as session:
                    legacy = session.scalar(select(CutRemnant).where(CutRemnant.dataset_id == dataset,
                        CutRemnant.remnant_id == "physical-edge"))
                    legacy.status = "available"  # Historical raw state, still quarantined in the read model.
                assert client.get(f"{API}/remnants/physical-edge", params={"dataset_id": dataset}).json()["status"] == "withdrawn"
            body["expected_version"] += 1
            route += "/verify"
        success = client.post(route, json=body, headers={"Idempotency-Key": "confirmed"})
        assert success.status_code == 200, success.text
        assert success.json()["children"][0]["status"] == "available"
        assert success.json()["remnant"]["version"] == body["expected_version"] + 1
        # New execution refs and new IDs cannot mint another output set.
        retry = client.post(f"{API}/remnants/{rid}/children", json={**body,
            "expected_version": body["expected_version"] + 1, "children": [child("new-id", 4, 4, 0, 0)]})
        assert retry.status_code == 409 and retry.json()["code"] == "OUTPUTS_ALREADY_RECORDED"
