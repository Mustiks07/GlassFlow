"""Real import/C2 sources/SQLite/PDF. Assumptions are explicit, never human timings."""

import io
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from glassflow.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as connection:
        connection.get("/api/v1/session")
        yield connection


def post(client, path, body, key):
    response = client.post("/api/v1" + path, json=body, headers={"Idempotency-Key": key})
    assert response.status_code in {200, 202}, response.text
    return response.json()


@pytest.fixture
def projection_request(client, imported):
    d = post(client, f"/datasets/{imported['dataset_id']}/working-copy", {}, "workspace")["dataset_id"]
    job = post(client, "/cutting/solve", dict(dataset_id=d, config=dict(profile="quick", time_limit_seconds=2)), "solve")
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        value = client.get(f"/api/v1/jobs/{job['job_id']}").json()
        if value["state"] in {"completed", "failed"}:
            break
        time.sleep(.1)
    assert value["state"] == "completed", {"job": value,
        "coordinator_healthy": client.app.state.coordinator.healthy,
        "coordinator_failure": client.app.state.coordinator.last_failure}
    plan = value["result"]
    placed = next(p for p in plan["placements"] if p["remnant_id"] != "NEW")
    draft = post(client, f"/plans/{plan['plan_id']}/draft", dict(dataset_id=d, base_revision=plan["revision"],
        edits=[dict(part_id=placed["part_id"], action="unplace")]), "draft")
    response = client.post(f"/api/v1/plans/{plan['plan_id']}/validate", params=dict(dataset_id=d, revision=draft["plan"]["revision"]))
    assert response.status_code == 200 and response.json()["valid"]
    sources = client.get("/api/v1/economics/scenarios/sources", params=dict(dataset_id=d)).json()["results"]
    low, high = sorted(sources, key=lambda r: float(r["material_value_tg"]))[:2]
    return dict(dataset_id=d, name="Тест сценария с допущениями", baseline_ref=low["reference"], final_ref=high["reference"],
        assumptions=dict(monthly_dataset_multiplier="1", monthly_operations="100", hourly_rate_tg="3600",
            hourly_rate_basis="Явное тестовое допущение", monthly_volume_basis="Сценарий 100 операций",
            ai_monthly_tg="0", ai_cost_basis="Локальный режим", hosting_monthly_tg="0", support_monthly_tg="0",
            implementation_tg="1000", implementation_basis="Допущение внедрения", material_use_fraction="1",
            material_use_basis="Сценарное использование прироста"))


def test_projection_unknown_labor_real_sources_pdf_and_retry(client, projection_request, tmp_path):
    body = projection_request
    data = post(client, "/economics/projections", body, "projection")
    assert data["evidence_mode"] == "explicit_assumptions"
    assert data["measured_release_eligible"] is False
    assert data["results"]["labor_capacity_value_tg"] is None
    assert data["results"]["confirmed_cash_savings_tg"] is None
    assert "labor_studies" not in data
    assert post(client, "/economics/projections", body, "projection") == data
    params = dict(dataset_id=body["dataset_id"])
    url = f"/api/v1/economics/projections/{data['projection_id']}"
    assert client.get(url, params=params).json() == data
    assert client.get("/api/v1/economics/projections", params=params).json() == [data]
    pdf = client.get(url + "/pdf", params=params)
    assert pdf.status_code == 200, pdf.text if pdf.status_code != 200 else ""
    reader = PdfReader(io.BytesIO(pdf.content))
    assert len(reader.pages) == 1
    text = reader.pages[0].extract_text()
    assert "НЕ ИЗМЕРЕННЫЙ ЭФФЕКТ" in text
    assert "Время не включено" in text
    assert "Ставка:" not in text and "операций/месяц" not in text
    assert data["result_hash"] in text.replace("\n", "")
    # The contest report pipeline accepts a labelled projection as a separate mode,
    # while preserving strict measured-study acceptance below.
    from glassflow.modules.platform.economic_projections import for_manifest
    from glassflow.modules.platform.reports import build_reports
    _, selected_dataset, selected_plan, revision = data["final_ref"].split(":")
    manifest = dict(run_id="report-pipeline-regression", dataset_id=selected_dataset, input_hash="test-input",
        source_hashes=data["source_hashes"], status="ready",
        module_provenance=dict(cutting=dict(plan_id=selected_plan, revision=int(revision))))
    assert for_manifest(data, manifest).results.model_dump() == data["results"]
    invalid = manifest | dict(module_provenance=dict(cutting=dict(plan_id="wrong-plan", revision=int(revision))))
    with pytest.raises(ValueError, match="accepted cutting plan"):
        for_manifest(data, invalid)
    evidence_path = tmp_path / "projection-evidence.json"
    evidence_path.write_text(json.dumps(dict(manifest=manifest, economic_projection=data)), encoding="utf-8")
    font = next(p for p in (Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")) if p.is_file())
    built = build_reports(evidence_path, tmp_path / "reports", font, only="economics")
    assert built["economics_mode"] == "explicit_assumptions"
    assert built["economics"] == data["results"] and built["visual_review"] == "not_run"
    assert len(PdfReader(tmp_path / "reports/economics.pdf").pages) == 1
    # A projection does not bypass the measured wizard's ten-pair guard.
    measured = dict(body, study_id="not-a-study", study_version=0)
    response = client.post("/api/v1/economics/scenarios/wizard", json=measured, headers={"Idempotency-Key": "measured"})
    assert response.status_code == 404
    response = client.post("/api/v1/economics/projections", json=body | {"final_ref": body["baseline_ref"]},
        headers={"Idempotency-Key": "bad-source"})
    assert response.status_code == 409


def test_projection_negative_time_and_sensitivity_no_fabricated_measurements(client, projection_request):
    body = projection_request | dict(assumed_saved_seconds="-30", labor_assumption_basis="Сценарий: приложение медленнее")
    body["assumptions"] = body["assumptions"] | dict(support_monthly_tg="1000000",
        sensitivity=dict(monthly_operations=dict(low="10", high="200")))
    data = post(client, "/economics/projections", body, "negative")
    assert data["results"]["labor_capacity_value_tg"] == "-3000"
    assert data["results"]["payback_months"] is None
    assert float(data["results"]["net_range_low_tg"]) < float(data["results"]["net_range_high_tg"])
    invalid = client.post("/api/v1/economics/projections", json=body | dict(labor_assumption_basis=" "),
        headers={"Idempotency-Key": "no-basis"})
    assert invalid.status_code == 422
