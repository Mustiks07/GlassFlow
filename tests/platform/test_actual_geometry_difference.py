"""Equal area does not make a different manufactured shape the requested part."""

import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

from glassflow.main import create_app


def test_same_area_different_shape_requires_explanation_before_material_confirmation(tmp_path):
    spec = importlib.util.spec_from_file_location("geometry_difference_http_helpers",
        Path(__file__).resolve().parents[1] / "integration" / "test_runtime.py")
    rt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rt)
    with TestClient(create_app(tmp_path, testing=True)) as client:
        client.get("/api/v1/session")
        source = rt.post(client, "/datasets/demo")
        d = rt.post(client, f"/datasets/{source['dataset_id']}/working-copy", {})["dataset_id"]
        quote, _ = rt.quote(client, d)
        stock = client.get(f"/api/v1/datasets/{d}/remnants", params=dict(material_id=quote["material_id"],
            min_length_mm=600, min_width_mm=600, limit=200)).json()["items"]
        piece = next(r for r in stock if r["status"] == "available" and not r["defect"])
        sheet = rt.order(client, d, quote, piece["remnant_id"])
        for operation in ("confirm", "reserve", "warehouse-check", "handover"):
            sheet = rt.action(client, sheet, operation)
        body = dict(dataset_id=d, subject_type="order", subject_id=sheet["order_id"],
            expected_version=sheet["version"], execution_ref="new", execution_version=1,
            operator="test-operator", note="Synthetic geometry correction regression")
        template = rt.post(client, "/cutting/execution-template", body)
        # 450×370 and 500×333 both have area166500; they are different shapes.
        template["parts"][0]["dimensions"] = dict(length_mm=500, width_mm=333)
        execution = rt.post(client, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")})
        body.update({k: execution[k] for k in ("execution_ref", "execution_version")})
        assessment = rt.post(client, "/material-use/preview", body)
        assert assessment["actual_area_mm2"] == assessment["planned_area_mm2"] == 166500
        response = client.post("/api/v1/material-use", json=body, headers={"Idempotency-Key": "without-explanation"})
        assert response.status_code == 422 and response.json()["code"] == "MATERIAL_DISCREPANCY_REASON_REQUIRED"
        confirmed = rt.post(client, "/material-use", body | dict(discrepancy_reason="Actual manufactured shape differs from request"))
        assert confirmed["receipt"]["assessment"]["requested_geometry_difference_part_ids"]
