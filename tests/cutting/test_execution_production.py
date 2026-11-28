"""Actual imported HTTP/U06 production, partial progress, rollback and two generations."""

import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

from glassflow.core.errors import AppError
from glassflow.main import create_app
from glassflow.modules.cutting.workflows import MaterialSource


def helpers():
    spec = importlib.util.spec_from_file_location("production_actual_http_helpers",
        Path(__file__).resolve().parents[1] / "integration" / "test_runtime.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def actual_production(client, dataset=None, parent=None, size=(200, 100), child_id="production-child", make_parallel=False):
    h = helpers()
    if dataset is None:
        source = h.post(client, "/datasets/demo")
        dataset = h.post(client, f"/datasets/{source['dataset_id']}/working-copy", {})["dataset_id"]
    quote, _ = h.quote(client, dataset, dimensions={"length_mm": size[0], "width_mm": size[1]})
    parent = parent or quote["candidate_refs"][0]["remnant_id"]
    sheet = h.order(client, dataset, quote, parent)
    for operation in ("confirm", "reserve", "warehouse-check", "handover"):
        sheet = h.action(client, sheet, operation)
    body = dict(dataset_id=dataset, subject_type="order", subject_id=sheet["order_id"],
        expected_version=sheet["version"], execution_ref="new", execution_version=1,
        operator="Synthetic real API operator", note="Operator confirmation of actual geometry", discrepancy_reason="")
    template = h.post(client, "/cutting/execution-template", body)
    execution = h.post(client, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")})
    parallel = None
    if make_parallel:
        other = h.post(client, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")})
        parallel = body | {"execution_ref": other["execution_ref"], "execution_version": other["execution_version"]}
    profile = dict(technology="guillotine_rectangular", equipment_ref="Synthetic explicitly confirmed test equipment",
        kerf_mm=0, confirmed_by="Synthetic operator", note="Zero width explicitly confirmed for this test; not inferred from gap")
    program_request = dict(dataset_id=dataset, execution_ref=execution["execution_ref"], execution_version=1,
                           remnant_id=parent, profile=profile)
    built = h.post(client, "/cutting/cut-program", program_request)
    assert built["program"]["status"] == "certified_sequence", built
    assert not built["replay"]["physical_execution_confirmed"]
    replay = h.post(client, "/cutting/cut-program/verify", program_request | {"program": built["program"]})
    usable = [r for r in replay["offcuts"].values() if min(r["length_mm"], r["width_mm"]) > 15]
    assert usable
    geometry = max(usable, key=lambda r: r["length_mm"] * r["width_mm"])
    child = dict(remnant_id=child_id, dimensions={"length_mm": geometry["length_mm"], "width_mm": geometry["width_mm"]},
                 location_raw="Учебный стеллаж B", x_mm=geometry["x_mm"], y_mm=geometry["y_mm"])
    attached = h.post(client, f"/cutting/executions/{execution['execution_ref']}/production",
        dict(dataset_id=dataset, expected_version=1, operator="Synthetic warehouse operator",
             note="Actual outputs separately confirmed", programs=[built["program"]],
             output_sets=[dict(remnant_id=parent, children=[child])]))
    body |= {"execution_ref": attached["execution_ref"], "execution_version": attached["execution_version"]}
    return body, parent, child, built["program"], parallel


def progress(client, body, program, count, expected=0):
    return helpers().post(client, f"/cutting/executions/{body['execution_ref']}/progress", dict(
        dataset_id=body["dataset_id"], expected_version=expected,
        completed_operations={program["remnant_id"]: count}, operator="Synthetic actual operator",
        note="Operator-observed progress, not a sensor"))


def test_partial_restart_atomic_outputs_rollback_and_semantic_replay(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        client.get("/api/v1/session")
        body, parent, child, program, parallel = actual_production(client, make_parallel=True)
        assert len(program["operations"]) > 1
        first = progress(client, body, program, 1)
        assert not first["complete"]
        other_preview = client.post("/api/v1/material-use/preview", json=parallel)
        assert other_preview.status_code == 409 and other_preview.json()["code"] == "PHYSICAL_EXECUTION_STARTED"
        other_confirm = client.post("/api/v1/material-use", json=parallel, headers={"Idempotency-Key": "parallel-bypass"})
        assert other_confirm.status_code == 409 and other_confirm.json()["code"] == "PHYSICAL_EXECUTION_STARTED"
        preview = client.post("/api/v1/material-use/preview", json=body)
        assert preview.status_code == 409 and preview.json()["code"] == "PHYSICAL_EXECUTION_INCOMPLETE"
        piece = client.get(f"/api/v1/remnants/{parent}", params={"dataset_id": body["dataset_id"]}).json()
        for metadata in ({"location_raw": "Observed rack B"}, {"age_days": (piece["age_days"] or 0) + 1},
                         {"defect": piece["defect"]}):
            changed = client.patch(f"/api/v1/remnants/{parent}", json={"dataset_id": body["dataset_id"],
                "expected_version": piece["version"], "reason": "Synthetic metadata audit", **metadata})
            assert changed.status_code == 409 and changed.json()["code"] == "PHYSICAL_EXECUTION_STARTED"
        assert client.get(f"/api/v1/remnants/{parent}", params={"dataset_id": body["dataset_id"]}).json() == piece
        release = client.post(f"/api/v1/remnants/{parent}/release", json={"dataset_id": body["dataset_id"],
                                                                          "expected_version": piece["version"]})
        assert release.status_code == 409 and release.json()["code"] == "PHYSICAL_EXECUTION_STARTED"
        reservation_release = client.post(f"/api/v1/reservations/{piece['active_reservation_id']}/release",
            json={"dataset_id": body["dataset_id"], "expected_version": 0})
        assert reservation_release.status_code == 409 and reservation_release.json()["code"] == "PHYSICAL_EXECUTION_STARTED"
        owner = {"X-GlassFlow-Session": client.get("/api/v1/session").json()["session_token"]}
        backup = client.post("/api/v1/system/backup", headers=owner)
        assert backup.status_code == 200 and backup.json()["integrity"] == "ok", backup.text
        # Advance the live database after the snapshot, then explicitly restore the earlier actual cut.
        assert progress(client, body, program, len(program["operations"]), expected=1)["complete"]
        restored = client.post("/api/v1/system/restore", headers=owner,
            json={"backup_id": backup.json()["backup_id"], "confirm_replace": True})
        assert restored.status_code == 200 and restored.json()["status"] == "pending_restart", restored.text
    # Start a new native service and reopen the restored partial production reservation.

    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        client.get("/api/v1/session")
        found = client.get("/api/v1/cutting/executions", params={"dataset_id": body["dataset_id"],
            "subject_type": body["subject_type"], "subject_id": body["subject_id"]})
        assert found.status_code == 200, found.text
        resumed = next(row for row in found.json() if row["state"] == "in_progress")
        body["execution_ref"], body["execution_version"] = resumed["execution_ref"], resumed["execution_version"]
        detail = client.get(f"/api/v1/cutting/executions/{body['execution_ref']}", params={"dataset_id": body["dataset_id"]})
        assert detail.status_code == 200 and detail.json()["parts"] and detail.json()["programs"]
        history = client.get(f"/api/v1/cutting/executions/{body['execution_ref']}/production",
                             params={"dataset_id": body["dataset_id"]}).json()
        assert history["progress"]["completed_operations"][parent] == 1
        assert client.post("/api/v1/material-use/preview", json=parallel).status_code == 409
        final = progress(client, body, program, len(program["operations"]), expected=1)
        assert final["complete"]

        class FailAfterActualOutputs(MaterialSource):
            def confirm(self, *args, **kwargs):
                super().confirm(*args, **kwargs)
                raise AppError(409, "INJECTED_AFTER_PHYSICAL_OUTPUTS", "Test fault before immutable ledger write")

        app.state.services.material_use = FailAfterActualOutputs()
        failed = client.post("/api/v1/material-use", json=body, headers={"Idempotency-Key": "physical-rollback"})
        assert failed.status_code == 409 and failed.json()["code"] == "INJECTED_AFTER_PHYSICAL_OUTPUTS", failed.text
        assert client.get(f"/api/v1/remnants/{child['remnant_id']}", params={"dataset_id": body["dataset_id"]}).status_code == 404
        piece = client.get(f"/api/v1/remnants/{parent}", params={"dataset_id": body["dataset_id"]}).json()
        assert piece["status"] == "reserved"
        app.state.services.material_use = MaterialSource()
        usage = helpers().post(client, "/material-use", body, key="physical-rollback")
        assert helpers().post(client, "/material-use", body, key="physical-retry") == usage
        stored = client.get(f"/api/v1/remnants/{child['remnant_id']}", params={"dataset_id": body["dataset_id"]}).json()
        assert stored["status"] == "available" and stored["parent_remnant_id"] == parent and not stored["original"]
        response = client.get("/api/v1/cutting/events", params={"dataset_id": body["dataset_id"], "object_id": parent})
        assert response.status_code == 200, response.text
        events = response.json()
        balance = next(e["details"]["balance"] for e in events if e["action"] == "remnant.children_recorded")
        assert balance["parent_area_mm2"] == balance["manufactured_area_mm2"] + balance["children_area_mm2"] + balance["modelled_kerf_area_mm2"] + balance["unclassified_scrap_area_mm2"]


def test_next_real_order_uses_child_and_creates_verified_second_generation(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        client.get("/api/v1/session")
        body, _, child, _, _ = actual_production(client)
        helpers().post(client, "/material-use", body)
        length, width = child["dimensions"]["length_mm"], child["dimensions"]["width_mm"]
        second, parent, grandchild, _, _ = actual_production(client, dataset=body["dataset_id"], parent=child["remnant_id"],
            size=(max(1, (length - 10) // 2), max(1, (width - 10) // 2)), child_id="verified-grandchild")
        assert parent == child["remnant_id"]
        helpers().post(client, "/material-use", second)
        stored = client.get(f"/api/v1/remnants/{grandchild['remnant_id']}", params={"dataset_id": body["dataset_id"]}).json()
        assert stored["status"] == "available" and stored["parent_remnant_id"] == child["remnant_id"] and not stored["original"]
        report = client.get("/api/v1/cutting/material-balance-audit", params={"dataset_id": body["dataset_id"]}).json()
        assert len(report["parents"]) == 2 and all(not r["unverified_children"] and not r["area_exceeded"] for r in report["parents"])
