"""New synthetic input + real durable worker/SQLite/HTTP decision workflow."""

import hashlib
import importlib.util
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from glassflow.core.composition import domain_services
from glassflow.core.jobs import Handler
from glassflow.core.models import DatasetRow
from glassflow.main import create_app
from glassflow.modules.cutting.scenarios import solve_scenarios, store_scenarios, validate_scenarios
from glassflow.modules.cutting.uow import write_transaction

from .conftest import make_snapshot, register


@pytest.fixture()
def scenario_runtime(tmp_path):
    from glassflow.modules.cutting.proofs import solve_area_proof, store_area_proof, validate_area_proof

    services = domain_services()
    services.job_handlers["cutting.area-proof"] = Handler(solve_area_proof, validate=validate_area_proof)
    services.result_hooks["cutting.area-proof"] = store_area_proof
    services.job_handlers["cutting.scenarios"] = Handler(solve_scenarios, validate=validate_scenarios)
    services.result_hooks["cutting.scenarios"] = store_scenarios
    app = create_app(tmp_path, services=services, testing=True)
    with TestClient(app) as client:
        client.get("/api/v1/health")
        with write_transaction(app.state.session_factory) as session:
            session.add(DatasetRow(id="decision-new", name="Synthetic new decision", mode="workspace",
                                  fingerprint="new-data", source_hashes={}, row_counts={}))
        register(app, "decision-new", make_snapshot(
            [("piece-α", "clear-4", 60, 40, False), ("piece-β", "clear-4", 60, 40, False)],
            [("part-renamed", "known-order", "clear-4", 20, 20, False)]))
        yield app, client


def solve(client, **changes):
    body = {"dataset_id": "decision-new", "strategies": ["max_area", "whole_orders", "min_changes"],
            "config": {"profile": "quick", "time_limit_seconds": 3, "minimum_free_remnants": 0}, **changes}
    response = client.post("/api/v1/cutting/scenarios/solve", json=body, headers={"Idempotency-Key": str(time.time_ns())})
    assert response.status_code == 202, response.text
    job = response.json()
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        value = client.get(f"/api/v1/jobs/{job['job_id']}").json()
        if value["state"] not in {"queued", "running"}:
            assert value["state"] == "completed", value
            scenario_id = value["result"]["scenario"]["scenario_id"]
            response = client.get(f"/api/v1/cutting/scenarios/{scenario_id}", params={"dataset_id": "decision-new"})
            assert response.status_code == 200, response.text
            return response.json()
        time.sleep(.05)
    pytest.fail("Scenario worker exceeded its bounded test deadline")


def confirm(client, scenario, candidate, key="decision-confirm"):
    used = {p["remnant_id"] for p in candidate["plan"]["placements"] if p["remnant_id"] != "NEW"}
    body = {"dataset_id": scenario["dataset_id"], "expected_version": scenario["version"],
        "candidate_id": candidate["candidate_id"], "owner_context": "new-manager",
        "expected_remnant_versions": {rid: scenario["snapshot"]["remnant_versions"][rid] for rid in used}}
    return client.post(f"/api/v1/cutting/scenarios/{scenario['scenario_id']}/confirm", json=body,
                       headers={"Idempotency-Key": key})


def test_complete_alternatives_preview_no_reserve_then_canonical_confirm(scenario_runtime):
    _, client = scenario_runtime
    scenario = solve(client)
    assert scenario["state"] == "ready"
    assert len(scenario["alternatives"]) == 3
    assert all(a["plan"] is None or len(a["plan"]["placements"]) == 1 for a in scenario["alternatives"])
    assert all(r["status"] == "available" for r in client.get("/api/v1/remnants", params={"dataset_id": "decision-new"}).json())
    candidate = scenario["alternatives"][0]
    assert candidate["proof"]["certificate_verified"]
    first = confirm(client, scenario, candidate)
    assert first.status_code == 200, first.text
    assert first.json()["state"] == "confirmed"
    assert confirm(client, scenario, candidate).json() == first.json()
    assert confirm(client, scenario, candidate, "new-key").status_code == 409
    assert len([r for r in client.get("/api/v1/remnants", params={"dataset_id": "decision-new"}).json()
                if r["status"] == "reserved"]) == 1


def test_stock_change_makes_all_alternatives_stale(scenario_runtime):
    _, client = scenario_runtime
    scenario = solve(client, strategies=["max_area"])
    changed = client.patch("/api/v1/remnants/piece-β/measurement", json={"dataset_id": "decision-new",
        "expected_version": 0, "dimensions": {"length_mm": 61, "width_mm": 40}, "reason": "Actual operator remeasurement"})
    assert changed.status_code == 200
    assert confirm(client, scenario, scenario["alternatives"][0]).status_code == 409
    current = client.get(f"/api/v1/cutting/scenarios/{scenario['scenario_id']}", params={"dataset_id": "decision-new"}).json()
    assert current["state"] == "stale"


def test_repair_preserves_historical_reference_and_reports_real_changes(scenario_runtime):
    _, client = scenario_runtime
    first = solve(client, strategies=["max_area"])
    assert confirm(client, first, first["alternatives"][0]).status_code == 200
    active = client.get("/api/v1/plans/active", params={"dataset_id": "decision-new"}).json()
    used = active["placements"][0]["remnant_id"]
    current = client.get(f"/api/v1/remnants/{used}", params={"dataset_id": "decision-new"}).json()
    changed = client.patch(f"/api/v1/remnants/{used}/measurement", json={"dataset_id": "decision-new",
        "expected_version": current["version"], "dimensions": {"length_mm": 25, "width_mm": 25}, "reason": "Actual remeasurement"})
    assert changed.status_code == 200
    repaired = solve(client, base_plan_id=active["plan_id"], strategies=["max_area", "min_changes"])
    assert repaired["comparison_reference"]["plan_id"] == active["plan_id"]
    assert not repaired["reference_is_current_feasible"]
    stable = repaired["alternatives"][1]
    assert stable["plan"] is not None and stable["changed_part_ids"] == ["part-renamed"]
    assert stable["status"] == "available"


def test_free_original_is_full_valid_alternative_on_same_snapshot(scenario_runtime):
    _, client = scenario_runtime
    scenario = solve(client, strategies=["max_area", "free_original"], free_remnant_ids=["piece-α"])
    alternative = scenario["alternatives"][1]
    assert alternative["plan"] is not None and "piece-α" not in {
        p["remnant_id"] for p in alternative["plan"]["placements"]}
    assert "piece-α" in alternative["free_original_remnant_ids"]
    assert alternative["delta_covered_area_mm2"] == 0


def test_operator_interval_profile_keeps_actual_stock_and_checks_nominal(scenario_runtime):
    _, client = scenario_runtime
    scenario = solve(client, strategies=["max_area"], profile="operator_interval_lower",
        measurement_intervals=[{"remnant_id": "piece-α", "operator": "actual-person", "note": "Synthetic bounds",
            "low": {"length_mm": 50, "width_mm": 35}, "nominal": {"length_mm": 60, "width_mm": 40},
            "high": {"length_mm": 65, "width_mm": 45}}])
    assert scenario["snapshot"]["profile"] == "operator_interval_lower"
    assert scenario["alternatives"][0]["plan"] is not None
    current = client.get("/api/v1/remnants/piece-α", params={"dataset_id": "decision-new"}).json()
    assert current["dimensions"] == {"length_mm": 60, "width_mm": 40}


def test_active_kb_rollback_to_existing_source_invalidates_scenario(scenario_runtime):
    app, client = scenario_runtime
    from sqlalchemy import func, select

    from glassflow.core.models import SourceRow

    original = (Path(__file__).resolve().parents[2] / "inputs/PACK_for_teams/2_assistant_crm/ksm_knowledge_base.json").read_bytes()
    changed = json.loads(original)
    product = next(p for p in changed["товары"] if p["id"] == "steklo-6-prozrachnoe")
    product["цена_за_м2_тг"] += 101
    updated = json.dumps(changed, ensure_ascii=False).encode("utf-8")
    with write_transaction(app.state.session_factory) as session:
        session.add(SourceRow(dataset_id="decision-new", kind="kb", filename="original.json", content=original,
                              sha256=hashlib.sha256(original).hexdigest(), row_count=1))
    changed_head = client.post("/api/v1/datasets/decision-new/kb", data={"expected_version": "0"},
        files={"file": ("price.json", updated, "application/json")}, headers={"Idempotency-Key": "first-price"})
    assert changed_head.status_code == 200, changed_head.text
    scenario = solve(client, strategies=["max_area"])
    with app.state.session_factory() as session:
        count = session.scalar(select(func.count()).select_from(SourceRow).where(SourceRow.dataset_id == "decision-new"))
    rollback = client.post("/api/v1/datasets/decision-new/kb", data={"expected_version": "1"},
        files={"file": ("original.json", original, "application/json")}, headers={"Idempotency-Key": "rollback-price"})
    assert rollback.status_code == 200, rollback.text
    with app.state.session_factory() as session:
        assert count == session.scalar(select(func.count()).select_from(SourceRow).where(SourceRow.dataset_id == "decision-new"))
    current = client.get(f"/api/v1/cutting/scenarios/{scenario['scenario_id']}", params={"dataset_id": "decision-new"}).json()
    assert current["state"] == "stale"


def test_portfolio_plan_exposes_readonly_program_and_replay(scenario_runtime):
    _, client = scenario_runtime
    scenario = solve(client, strategies=["max_area"])
    assert confirm(client, scenario, scenario["alternatives"][0]).status_code == 200
    plan = client.get("/api/v1/plans/active", params={"dataset_id": "decision-new"}).json()
    rid = next(p["remnant_id"] for p in plan["placements"] if p["remnant_id"] != "NEW")
    request = {"dataset_id": "decision-new", "plan_revision": plan["revision"], "remnant_id": rid,
        "profile": {"technology": "guillotine_rectangular", "equipment_ref": "Synthetic equipment", "kerf_mm": 0,
                    "confirmed_by": "Synthetic operator", "note": "Explicit test profile"}}
    proposal = client.post(f"/api/v1/plans/{plan['plan_id']}/cut-program", json=request)
    assert proposal.status_code == 200, proposal.text
    assert proposal.json()["program"]["status"] == "certified_sequence"
    assert proposal.json()["source_plan"]["plan_id"] == plan["plan_id"] and not proposal.json()["physical_execution_confirmed"]
    checked = client.post(f"/api/v1/plans/{plan['plan_id']}/cut-program/verify", json={**request, "program": proposal.json()["program"]})
    assert checked.status_code == 200 and checked.json()["sequence_verified"]
    assert client.get(f"/api/v1/remnants/{rid}", params={"dataset_id": "decision-new"}).json()["status"] == "reserved"


def test_canonical_plan_commit_cannot_release_physically_started_piece(scenario_runtime):
    app, client = scenario_runtime
    from glassflow.contracts.cutting import CutPlan
    from glassflow.core.models import ObjectRow
    from glassflow.modules.cutting.service import CuttingService

    scenario = solve(client, strategies=["max_area"])
    assert confirm(client, scenario, scenario["alternatives"][0]).status_code == 200
    active = client.get("/api/v1/plans/active", params={"dataset_id": "decision-new"}).json()
    rid = active["placements"][0]["remnant_id"]
    with write_transaction(app.state.session_factory) as session:
        service = CuttingService(session)
        candidate = service.store_solver_plan("decision-new", CutPlan.model_validate(active))
        session.add(ObjectRow(dataset_id="decision-new", kind="cut_execution_progress", id="synthetic-physical-progress",
            version=1, data={"execution_ref": "synthetic-physical-progress", "parent_remnant_ids": [rid],
                "completed_operations": {rid: 1}, "complete": False}))
    current = client.get(f"/api/v1/remnants/{rid}", params={"dataset_id": "decision-new"}).json()
    response = client.post(f"/api/v1/plans/{candidate.plan_id}/commit", json={"dataset_id": "decision-new",
        "plan_revision": candidate.revision, "expected_remnant_versions": {rid: current["version"]}, "owner_context": "new-manager"})
    assert response.status_code == 409 and response.json()["code"] == "PHYSICAL_EXECUTION_STARTED", response.text
    still = client.get(f"/api/v1/remnants/{rid}", params={"dataset_id": "decision-new"}).json()
    assert still["status"] == "reserved" and still["active_reservation_id"] == current["active_reservation_id"]


def test_cancel_preserves_valid_full_scenario_checkpoint(scenario_runtime):
    app, _ = scenario_runtime
    from copy import deepcopy

    from glassflow.contracts.cutting import ScenarioSolveRequest
    from glassflow.modules.cutting.scenarios import prepare_scenario_job

    with app.state.session_factory() as session:
        payload = prepare_scenario_job(session, ScenarioSolveRequest(dataset_id="decision-new",
            config={"profile": "quick", "time_limit_seconds": 3, "minimum_free_remnants": 0}))

    class CancelAfterFirstFullBundle:
        stopped = False
        checkpoints = []

        def cancelled(self):
            return self.stopped

        def progress(self, *_):
            pass

        def incumbent(self, result):
            assert validate_scenarios(payload, result)
            with write_transaction(app.state.session_factory) as session:
                store_scenarios(session, "decision-new", result)
            self.checkpoints.append(deepcopy(result))
            self.stopped = True

    context = CancelAfterFirstFullBundle()
    result = solve_scenarios(payload, context)
    assert context.checkpoints and result["scenario"]["stop_reason"] == "cancelled"
    assert all(len(value["scenario"]["baseline"]["placements"]) == 1 for value in context.checkpoints)
    assert validate_scenarios(payload, result)
    first = context.checkpoints[0]
    sid = first["scenario"]["scenario_id"]
    with app.state.session_factory() as session:
        from glassflow.modules.cutting.scenarios import get_scenario
        assert get_scenario(session, "decision-new", sid).scenario_id == sid
    candidate = next(a for a in first["scenario"]["alternatives"] if a["plan"])
    from glassflow.contracts.cutting import ScenarioConfirmRequest
    from glassflow.modules.cutting.scenarios import confirm_scenario
    expected = {p["remnant_id"]: first["scenario"]["snapshot"]["remnant_versions"][p["remnant_id"]]
        for p in candidate["plan"]["placements"] if p["remnant_id"] != "NEW"}
    with write_transaction(app.state.session_factory) as session:
        selected = confirm_scenario(session, sid, ScenarioConfirmRequest(dataset_id="decision-new",
            expected_version=0, candidate_id=candidate["candidate_id"], expected_remnant_versions=expected, owner_context="cancel-reviewer"))
        assert selected.state == "confirmed"
        repeated = store_scenarios(session, "decision-new", first)
        assert repeated["state"] == "confirmed" and repeated["version"] == 1
    corrupt = deepcopy(context.checkpoints[0])
    corrupt["scenario"]["baseline"]["metrics"]["covered_area_mm2"] += 1
    assert not validate_scenarios(payload, corrupt)


def test_real_multiline_basket_choice_returns_canonical_selection_without_reserving(scenario_runtime):
    _, client = scenario_runtime
    specification = importlib.util.spec_from_file_location("scenario_actual_runtime_helpers",
        Path(__file__).resolve().parents[1] / "integration" / "test_runtime.py")
    helpers = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(helpers)
    source = helpers.post(client, "/datasets/demo")
    workspace = helpers.post(client, f"/datasets/{source['dataset_id']}/working-copy", {})
    d = workspace["dataset_id"]
    quotes = [helpers.quote(client, d, inventory_mode="none", dimensions=dict(length_mm=200, width_mm=100), quantity=2),
              helpers.quote(client, d, inventory_mode="none", dimensions=dict(length_mm=220, width_mm=120), quantity=1)]
    lines = [dict(line_id=f"line-{i}", text=f"Позиция {i}", request=r) for i, (_, r) in enumerate(quotes)]
    basket = helpers.post(client, "/baskets", dict(dataset_id=d, customer_ref="C-runtime", request_text="Две позиции", lines=lines))
    binding = dict(dataset_id=d, expected_version=basket["version"], operator="manager",
        lines=[dict(line_id=f"line-{i}", quote_id=q["quote_id"], quote_revision=q["revision"]) for i, (q, _) in enumerate(quotes)])
    selected = helpers.wait_job(client, helpers.post(client, f"/baskets/{basket['basket_id']}/selection", binding))
    job = helpers.post(client, "/cutting/scenarios/solve", dict(dataset_id=d, selection_ref=selected["selection_ref"],
        strategies=["max_area", "min_changes"], config={"profile": "quick", "time_limit_seconds": 3, "minimum_free_remnants": 0}))
    result = helpers.wait_job(client, job)
    scenario = client.get(f"/api/v1/cutting/scenarios/{result['scenario']['scenario_id']}",
        params={"dataset_id": d}).json()
    assert len(scenario["alternatives"]) == 2
    assert all(len(a["plan"]["placements"]) == 3 for a in scenario["alternatives"])
    chosen = scenario["alternatives"][0]
    confirmed = confirm(client, scenario, chosen)
    assert confirmed.status_code == 200, confirmed.text
    next_ref = confirmed.json()["selected_selection_ref"]
    assert next_ref and next_ref != selected["selection_ref"]
    basket = helpers.post(client, f"/baskets/{basket['basket_id']}/bind", binding | {
        "selection_ref": next_ref, "selection_version": 1})
    assert basket["state"] == "ready" and basket["reservation"] is None
    basket = helpers.action(client, basket, "confirm", kind="baskets")
    basket = helpers.action(client, basket, "reserve", kind="baskets")
    assert basket["reservation"]["state"] == "active"


def test_max_area_job_improves_valid_stored_all_new(scenario_runtime):
    from glassflow.contracts.cutting import SolverConfig
    from glassflow.modules.cutting.conversion import input_from_snapshot
    from glassflow.modules.cutting.engine import CuttingEngine
    from glassflow.modules.cutting.service import CuttingService

    app, client = scenario_runtime
    with write_transaction(app.state.session_factory) as session:
        service = CuttingService(session)
        data = input_from_snapshot(service.load_snapshot("decision-new"), config=SolverConfig(
            profile="quick", time_limit_seconds=2, minimum_free_remnants=0))
        data.unavailable_remnant_ids = [r.remnant_id for r in data.remnants]
        stored = service.store_solver_plan("decision-new", CuttingEngine().solve(data))
    scenario = solve(client, base_plan_id=stored.plan_id, strategies=["max_area"])
    alt = scenario["alternatives"][0]
    assert scenario["baseline"]["metrics"]["covered_area_mm2"] == 0
    assert alt["plan"]["metrics"]["covered_area_mm2"] == alt["delta_covered_area_mm2"] == 400
    assert alt["proof"]["certified_area_optimal"]
    assert all(r["status"] == "available" for r in client.get(
        "/api/v1/remnants", params={"dataset_id": "decision-new"}).json())


def test_durable_tempered_job_honors_rotated_required_part(scenario_runtime):
    app, client = scenario_runtime
    dataset = "tempered-worker"
    with write_transaction(app.state.session_factory) as session:
        session.add(DatasetRow(id=dataset, name=dataset, mode="workspace", fingerprint=dataset,
                              source_hashes={}, row_counts={}))
    register(app, dataset, make_snapshot([("sheet", "temp-6", 100, 70, False)],
        [("p", "o", "temp-6", 68, 99, False), ("bigger", "o", "temp-6", 102, 72, False)]))
    job = client.post("/api/v1/cutting/solve", json={"dataset_id": dataset, "locks": [
        {"part_id": "p", "remnant_id": "sheet", "lock_kind": "placement", "x_mm": 0, "y_mm": 0, "rot": 1}],
        "config": {"profile": "quick", "time_limit_seconds": 3, "minimum_free_remnants": 0}})
    assert job.status_code == 202, job.text
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        state = client.get(f"/api/v1/jobs/{job.json()['job_id']}").json()
        if state["state"] not in {"queued", "running"}:
            break
        time.sleep(.05)
    assert state["state"] == "completed", state
    plan = state["result"]
    assert plan["metrics"]["covered_area_mm2"] == 68 * 99
    required = next(row for row in plan["placements"] if row["part_id"] == "p")
    assert required["remnant_id"] == "sheet" and required["rot"] == 1


def test_area_proof_background_job_persists_verified_minimum(scenario_runtime):
    from glassflow.contracts.cutting import SolverConfig, SolveRequest
    from glassflow.core.models import ObjectRow
    from glassflow.modules.cutting.engine import CuttingEngine
    from glassflow.modules.cutting.proofs import certificate_cache_id, create_certificate, store_area_proof
    from glassflow.modules.cutting.service import CuttingService

    app, client = scenario_runtime
    dataset = "decision-new"
    with write_transaction(app.state.session_factory) as session:
        service = CuttingService(session)
        task = service.solve_input(SolveRequest(dataset_id=dataset, config=SolverConfig(
            minimum_free_remnants=0, profile="quick", time_limit_seconds=2)))
        plan = service.store_solver_plan(dataset, CuttingEngine().solve(task))
    path = f"/api/v1/plans/{plan.plan_id}/quality-certificate"
    body = {"dataset_id": dataset, "revision": plan.revision, "budget_seconds": 1}
    started = client.post(path + "/jobs", json=body, headers={"Idempotency-Key": "tighten-once"})
    assert started.status_code == 202, started.text
    assert client.post(path + "/jobs", json=body,
        headers={"Idempotency-Key": "tighten-once"}).json()["job_id"] == started.json()["job_id"]
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        job = client.get(f"/api/v1/jobs/{started.json()['job_id']}").json()
        if job["state"] not in {"queued", "running"}:
            break
        time.sleep(.05)
    assert job["state"] == "completed", job
    result = client.get(path, params={"dataset_id": dataset}).json()
    assert result["certificate"] == job["result"]["certificate"]
    assert result["report"]["certified_area_optimal"]
    with write_transaction(app.state.session_factory) as session:
        service = CuttingService(session)
        data, _ = service.quality_snapshot(dataset, plan.plan_id, plan.revision)
        weaker = create_certificate(data)
        for row in weaker.constraints:
            row.dual_numerator *= 2
        weaker.upper_bound_numerator_mm2 *= 2
        store_area_proof(session, dataset, {"cutting_snapshot": data.model_dump(mode="json"),
                                           "certificate": weaker.model_dump(mode="json")})
        entry = session.get(ObjectRow, (dataset, "cut_area_certificate", certificate_cache_id(data)))
        assert entry.version == 1 and entry.data == result["certificate"]
        entry.data = entry.data | {"upper_bound_numerator_mm2": 0}
    recovered = client.get(path, params={"dataset_id": dataset})
    assert recovered.status_code == 200 and recovered.json()["report"]["certified_area_optimal"]
    with app.state.session_factory() as session:
        assert session.get(ObjectRow, (dataset, "cut_area_certificate", certificate_cache_id(data))).version == 2


def test_d1_retains_improved_checkpoint_if_inner_search_is_interrupted(scenario_runtime, monkeypatch):
    from glassflow.contracts.cutting import ScenarioSolveRequest, SolveRequest
    from glassflow.modules.cutting.engine import CuttingEngine
    from glassflow.modules.cutting.scenarios import prepare_scenario_job
    from glassflow.modules.cutting.service import CuttingService

    app, _ = scenario_runtime
    with write_transaction(app.state.session_factory) as session:
        service = CuttingService(session)
        body = ScenarioSolveRequest(dataset_id="decision-new", strategies=["max_area"],
            config={"profile": "quick", "time_limit_seconds": 3, "minimum_free_remnants": 0})
        task = service.solve_input(SolveRequest(dataset_id=body.dataset_id, config=body.config))
        task.unavailable_remnant_ids = [r.remnant_id for r in task.remnants]
        body.base_plan_id = service.store_solver_plan(body.dataset_id, CuttingEngine().solve(task)).plan_id
        payload = prepare_scenario_job(session, body)

    class Interrupted:
        values = []
        def progress(self, *args):
            pass
        def cancelled(self):
            return False
        def incumbent(self, value):
            self.values.append(value)

    ctx = Interrupted()
    actual = CuttingEngine.solve
    def interrupt_before_return(engine, task, bridge):
        result = actual(engine, task, bridge)
        assert result.metrics.covered_area_mm2 == 400
        raise RuntimeError("simulated process loss before inner solver returns")
    monkeypatch.setattr(CuttingEngine, "solve", interrupt_before_return)
    with pytest.raises(RuntimeError, match="simulated process loss"):
        solve_scenarios(payload, ctx)
    assert ctx.values and all(validate_scenarios(payload, value) for value in ctx.values)
    last = ctx.values[-1]["scenario"]
    assert last["stop_reason"] == "search_in_progress" and last["baseline"]["metrics"]["covered_area_mm2"] == 0
    assert last["alternatives"][0]["plan"]["metrics"]["covered_area_mm2"] == 400
