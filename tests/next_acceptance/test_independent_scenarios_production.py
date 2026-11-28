"""Previously private D1/D3 protocols on changed imported inputs; real durable jobs/SQLite."""

import csv
import importlib.util
import io
import json
import time
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from glassflow.main import create_app

spec = importlib.util.spec_from_file_location("independent_previous_wave", Path(__file__).with_name("test_independent_workflows.py"))
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
runtime = h.runtime
post = h.post
API = "/api/v1"


def controlled_running_scenario_worker(payload, context):
    """Test-only controlled scheduling after a real validated incumbent publication.

    The real solver, ProcessContext validator, pipe, persistence hook, SQLite and
    REST cancellation remain in use. The gate only prevents natural completion
    before the test can deliver cancel, and never manufactures a plan or result.
    """
    from glassflow.core.jobs import Cancelled
    from glassflow.modules.cutting.scenarios import solve_scenarios

    class HoldAfterFirstPublishedIncumbent:
        sent = False

        def __getattr__(self, name):
            return getattr(context, name)

        def incumbent(self, value):
            if not self.sent:
                context.incumbent(value)  # Real independent validation + real process pipe.
                self.sent = True
                deadline = time.monotonic() + 12
                while not context.cancelled():
                    if time.monotonic() >= deadline:
                        raise RuntimeError("Controlled cancel was not delivered within its bounded window")
                    time.sleep(.01)
            raise Cancelled()

    return solve_scenarios(payload, HoldAfterFirstPublishedIncumbent())


def scenario(client, d, **extra):
    job = post(client, "/cutting/scenarios/solve", dict(dataset_id=d, strategies=["max_area", "whole_orders", "min_changes"],
        config=dict(profile="quick", time_limit_seconds=1, workers=1, minimum_free_remnants=0), **extra), status=202)
    completed = h.wait_job(client, job)
    sid = completed["result"]["scenario"]["scenario_id"]
    return client.get(API + f"/cutting/scenarios/{sid}", params={"dataset_id": d}).json(), job


def choose(client, value, candidate=None, owner="exam-scenario-owner", status=200):
    candidate = candidate or next(a for a in value["alternatives"] if a["plan"])
    used = {p["remnant_id"] for p in candidate["plan"]["placements"] if p["remnant_id"] != "NEW"}
    return post(client, f"/cutting/scenarios/{value['scenario_id']}/confirm", dict(dataset_id=value["dataset_id"],
        expected_version=value["version"], candidate_id=candidate["candidate_id"], owner_context=owner,
        expected_remnant_versions={rid: value["snapshot"]["remnant_versions"][rid] for rid in used}), status=status)


def test_private_D01_actual_scenario_owner_history_and_current_feasibility(runtime):
    client, d, _, _ = runtime
    value, _ = scenario(client, d)
    assert value["state"] == "ready" and len(value["alternatives"]) == 3
    assert all(a["plan"] and len(a["plan"]["placements"]) == 1 for a in value["alternatives"])
    assert value["baseline"]["metrics"]["covered_area_mm2"] == 713
    assert client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()["status"] == "available"
    chosen = choose(client, value)
    assert chosen["state"] == "confirmed"
    active = client.get(API + "/plans/active", params={"dataset_id": d}).json()
    other, _ = scenario(client, d, base_plan_id=active["plan_id"])
    assert choose(client, other, owner="another-owner", status=409)["code"] == "COMMITMENT_OWNER_CHANGED"
    piece = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    changed = client.patch(API + "/remnants/NX-R73/measurement", json=dict(dataset_id=d,
        expected_version=piece["version"], dimensions=dict(length_mm=20, width_mm=20), reason="Independent observed new dimensions"))
    assert changed.status_code == 200, changed.text
    repaired, _ = scenario(client, d, base_plan_id=active["plan_id"])
    assert repaired["comparison_reference"]["plan_id"] == active["plan_id"]
    assert not repaired["reference_is_current_feasible"]
    assert repaired["baseline"]["metrics"]["covered_area_mm2"] == 0
    assert all(a["plan"] is None or a["plan"]["metrics"]["covered_area_mm2"] == 0 for a in repaired["alternatives"])
    assert client.get(API + f"/cutting/scenarios/{other['scenario_id']}", params={"dataset_id": d}).json()["state"] == "stale"


def test_D1_current_KB_head_rollback_and_durable_saved_result(runtime):
    client, d, _, directory = runtime
    original = (h.frozen.FROZEN / "changed_kb.json").read_bytes()
    changed = json.loads(original)
    changed["товары"][0]["цена_за_м2_тг"] = 6871
    updated = client.post(API + f"/datasets/{d}/kb", data={"expected_version": "0"},
        files={"file": ("independent-next-price.json", json.dumps(changed, ensure_ascii=False).encode(), "application/json")},
        headers={"Idempotency-Key": "independent-new-head"})
    assert updated.status_code == 200, updated.text
    value, job = scenario(client, d)
    rollback = client.post(API + f"/datasets/{d}/kb", data={"expected_version": "1"},
        files={"file": ("original-price.json", original, "application/json")},
        headers={"Idempotency-Key": "independent-rollback-existing"})
    assert rollback.status_code == 200, rollback.text
    stale = client.get(API + f"/cutting/scenarios/{value['scenario_id']}", params={"dataset_id": d}).json()
    assert stale["state"] == "stale"
    choose(client, stale, status=409)
    # Cancelling an already completed job never discards its accepted result.
    post(client, f"/jobs/{job['job_id']}/cancel?dataset_id={d}", {})
    with TestClient(create_app(directory, testing=True)) as reopened:
        reopened.get(API + "/session")
        saved = reopened.get(API + f"/jobs/{job['job_id']}").json()
        assert saved["result"]["scenario"]["scenario_id"] == value["scenario_id"]
        summaries = reopened.get(API + "/cutting/scenarios", params={"dataset_id": d}).json()
        assert any(s["scenario_id"] == value["scenario_id"] and s["state"] == "stale" for s in summaries)


def prepared_production(client, d, kb, child_id="NX-program-output"):
    sheet = h.ordered(client, d, kb, "NX-R73")
    body = dict(dataset_id=d, subject_type="order", subject_id=sheet["order_id"], expected_version=sheet["version"],
        execution_ref="new-operator-record", execution_version=1, operator="exam-warehouse", note="Actual geometry independently confirmed", discrepancy_reason="")
    template = post(client, "/cutting/execution-template", body)
    execution = post(client, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")})
    profile = dict(technology="guillotine_rectangular", equipment_ref="Synthetic independent equipment profile",
        kerf_mm=2, confirmed_by="exam-warehouse", note="2mm is explicitly entered test data, never inferred from 3mm contest gap")
    req = dict(dataset_id=d, execution_ref=execution["execution_ref"], execution_version=1, remnant_id="NX-R73", profile=profile)
    built = post(client, "/cutting/cut-program", req)
    assert built["program"]["status"] == "certified_sequence"
    assert built["replay"]["modelled_kerf_area_mm2"] > 0
    assert built["replay"]["physical_execution_confirmed"] is False
    leaf = max(built["replay"]["offcuts"].values(), key=lambda x: x["length_mm"] * x["width_mm"])
    child = dict(remnant_id=child_id, dimensions={k: leaf[k] for k in ("length_mm", "width_mm")},
        x_mm=leaf["x_mm"], y_mm=leaf["y_mm"], location_raw="NX recorded output")
    attach_body = dict(dataset_id=d, expected_version=1, programs=[built["program"]],
        output_sets=[dict(remnant_id="NX-R73", children=[child])], operator="exam-warehouse", note="Recorded physical program and output set")
    attached = post(client, f"/cutting/executions/{execution['execution_ref']}/production", attach_body)
    body |= {k: attached[k] for k in ("execution_ref", "execution_version")}
    return sheet, template, body, req, built


def test_private_D03_program_tamper_partial_release_newref_list_and_atomic_U06(runtime):
    client, d, kb, directory = runtime
    sheet, template, body, req, built = prepared_production(client, d, kb)
    tampered = deepcopy(built["program"])
    tampered["operations"][0]["coordinate_mm"] += 1
    post(client, "/cutting/cut-program/verify", req | {"program": tampered}, status=422)
    post(client, "/cutting/cut-program/verify", req | {"profile": req["profile"] | {"kerf_mm": 3}, "program": built["program"]}, status=422)
    progress_route = f"/cutting/executions/{body['execution_ref']}/progress"
    progress = post(client, progress_route, dict(dataset_id=d, expected_version=0, completed_operations={"NX-R73": 1},
        operator="exam-warehouse", note="First cut physically completed"))
    assert not progress["complete"]
    post(client, "/material-use", body, status=409)
    post(client, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")}, status=409)
    current = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    post(client, "/remnants/NX-R73/release", dict(dataset_id=d, expected_version=current["version"], reason="Cannot undo real cut"), status=409)
    with TestClient(create_app(directory, testing=True)) as reopened:
        reopened.get(API + "/session")
        saved = reopened.get(API + "/cutting/executions", params={"dataset_id": d}).json()
        found = next(x for x in saved if x["execution_ref"] == body["execution_ref"])
        assert found["state"] == "in_progress" and found["progress"]["completed_operations"]["NX-R73"] == 1
    complete = post(client, progress_route, dict(dataset_id=d, expected_version=progress["version"],
        completed_operations={"NX-R73": len(built["program"]["operations"])}, operator="exam-warehouse", note="All cuts physically confirmed"))
    assert complete["complete"]
    used = post(client, "/material-use", body)
    assert post(client, "/material-use", body)["usage_id"] == used["usage_id"]
    child = client.get(API + "/remnants/NX-program-output", params={"dataset_id": d}).json()
    assert child["status"] == "available" and not child["original"]


def test_D2_observed_measurement_after_partial_program_is_recordable_without_rewriting_geometry(runtime):
    client, d, kb, _ = runtime
    _, _, body, _, _ = prepared_production(client, d, kb)
    post(client, f"/cutting/executions/{body['execution_ref']}/progress", dict(dataset_id=d, expected_version=0,
        completed_operations={"NX-R73": 1}, operator="exam-warehouse", note="First cut observed"))
    current = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    # The measurement API explicitly directs the operator to recovery events after cuts start.
    response = client.post(API + "/recovery/events", json=dict(dataset_id=d, event_kind="measurement", remnant_id="NX-R73",
        expected_remnant_version=current["version"], dimensions=dict(length_mm=30, width_mm=20),
        operator="exam-warehouse", note="New actual measurement discovered after first cut", human_confirmed=True),
        headers={"Idempotency-Key": "partial-actual-measurement"})
    assert response.status_code == 200, response.text
    event = response.json()
    assert event["hold_active"] and not event["domain_change_applied"]


def test_D3_known_conflicting_output_identity_is_rejected_before_irreversible_cuts(runtime):
    client, d, kb, _ = runtime
    # Using an already existing parent ID for a future child is known to be impossible
    # before any physical progress, so preparing that immutable output set must fail.
    try:
        _, template, body, _, built = prepared_production(client, d, kb, child_id="NX-R73")
    except AssertionError as exc:
        assert "REMNANT_ID_EXISTS" in str(exc) or "DUPLICATE_REMNANT_ID" in str(exc) or "OUTPUT" in str(exc), str(exc)
    else:
        post(client, f"/cutting/executions/{body['execution_ref']}/progress", dict(dataset_id=d, expected_version=0,
            completed_operations={"NX-R73": len(built["program"]["operations"])}, operator="exam-warehouse", note="All physical cuts confirmed"))
        failed = post(client, "/material-use", body, status=409)
        post(client, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")}, status=409)
        summary = client.get(API + "/material-use/summary", params={"dataset_id": d}).json()
        assert summary["confirmation_count"] == 0  # Atomic rollback works, but the known bad output set is immutable now.
        raise AssertionError(f"Known child identity conflict accepted before cuts; after completing them U06={failed['code']}, correction/newref blocked")


def test_D4_untrusted_scripted_proposal_extra_owner_cannot_apply_or_override_pinned_request(runtime, monkeypatch):
    from glassflow.modules.intelligence.intent_proposals import operation_list
    from glassflow.modules.intelligence.providers.policy import (
        AIProfile,
        MemoryLedger,
        ModelRef,
        ResilientClient,
    )
    from glassflow.modules.intelligence.providers.settings import AIRuntime

    client, d, _, _ = runtime
    fake_spec = importlib.util.spec_from_file_location("independent_proposal_fake", h.ROOT / "tests/intelligence/fakes.py")
    fakes = importlib.util.module_from_spec(fake_spec)
    fake_spec.loader.exec_module(fakes)
    intelligence = client.app.state.refresh_intelligence()
    declaration = dict(goal="prepare_offer", compare_variants=True, line_refs=["line-1"], missing_line_ids=[],
        steps=operation_list("prepare_offer", True), operator="malicious-model-owner", kb_version="model-invented-head")
    provider = fakes.ScriptedProvider([fakes.reply(fakes.tool_call("submit_intent_plan", declaration))])
    profile = AIProfile(primary=ModelRef(provider="gemini", model_id="gemini-3.8-flash"), fallbacks=[], max_retries=0, turn_deadline_s=5)
    adapter = ResilientClient(profile=profile, providers={"gemini:gemini-3.8-flash": provider},
        ledger=MemoryLedger(), prompt_version="independent-adversarial-proposal")
    intelligence.runtime = AIRuntime(profile, adapter, "available", None)
    monkeypatch.setattr(client.app.state, "refresh_intelligence", lambda: intelligence)
    request_text = "Стекло 4 мм прозрачное 31×23 мм, 1 штука, без обработки. Покажите два варианта, без резерва."
    before = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    proposal = post(client, "/assistant/intent-proposals", dict(dataset_id=d, customer_ref="exam-customer-73",
        operator="exam-manager-73", request_text=request_text, requested_goal="prepare_offer", compare_variants=True, allow_ai=True))
    assert proposal["origin"] == "fallback" and proposal["rejection_code"] == "invalid_declaration"
    assert proposal["model_call_count"] == 1  # Scripted boundary call, never live-provider quality.
    assert proposal["operator"] == "exam-manager-73"
    create = dict(dataset_id=d, customer_ref=proposal["customer_ref"], operator=proposal["operator"],
        request_text=request_text, goal="prepare_offer", compare_variants=True, proposal_ref=proposal["proposal_id"])
    for changes in (dict(operator="foreign"), dict(customer_ref="foreign"), dict(request_text="Other request"),
                    dict(goal="reserve"), dict(compare_variants=False)):
        post(client, "/assistant/intent-plans", create | changes, status=409)
    after = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    assert before == after
    assert client.get(API + "/assistant/intent-plans", params={"dataset_id": d}).json() == []


def test_D1_running_cancel_keeps_published_valid_scenario_accessible_after_reopen(tmp_path):
    from glassflow.core.composition import domain_services

    services = domain_services()
    services.job_handlers["cutting.scenarios"] = replace(services.job_handlers["cutting.scenarios"],
        function=controlled_running_scenario_worker)
    with TestClient(create_app(tmp_path, services=services, testing=True)) as client:
        client.get(API + "/session")
        rows = io.StringIO(newline="")
        writer = csv.writer(rows, lineterminator="\n")
        writer.writerow(["order_id", "part_id", "material_id", "длина_мм", "ширина_мм", "премиум", "тип_изделия"])
        for i in range(36):
            writer.writerow([f"EX-O{i}", f"EX-P{i}", "clear-4", 171+i, 149+i, 0, "стекло"])
        files = []
        for name in h.frozen.FILES:
            data = (h.frozen.PACK / name).read_bytes()
            if name.endswith("orders_open.csv"):
                data = rows.getvalue().encode("utf-8")
            elif name.endswith("stock_open.csv"):
                data = h.frozen.csv_bytes(["remnant_id", "material_id", "длина_мм", "ширина_мм", "возраст_дней", "дефект", "место"],
                    ["EX-root", "clear-4", 857, 613, 73, 0, "NX bounded-cancel exam"])
            elif name.endswith("ksm_knowledge_base.json"):
                data = (h.frozen.FROZEN / "changed_kb.json").read_bytes()
            files.append(("files", (Path(name).name, data)))
        preview = client.post(API + "/imports/preview", files=files).json()
        assert not preview["errors"], preview
        imported = post(client, f"/imports/{preview['import_id']}/commit", dict(name="Independent bounded cancel", mode="source"))
        d = post(client, f"/datasets/{imported['dataset_id']}/working-copy", {})["dataset_id"]
        job = post(client, "/cutting/scenarios/solve", dict(dataset_id=d,
            strategies=["max_area", "whole_orders", "min_changes"],
            config=dict(profile="quick", time_limit_seconds=6, workers=1, minimum_free_remnants=0)), status=202)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            current = client.get(API + f"/jobs/{job['job_id']}").json()
            if current.get("last_valid_result") and current["state"] == "running":
                break
            assert current["state"] in {"queued", "running"}, "No running-cancel window: not a product failure"
            time.sleep(.01)
        else:
            raise AssertionError("No published incumbent within bounded test window")
        observed = current["last_valid_result"]["scenario"]
        observed_scenarios = {observed["scenario_id"]: deepcopy(observed)}
        cancelled = post(client, f"/jobs/{job['job_id']}/cancel?dataset_id={d}", {})
        assert cancelled["state"] == "running" and cancelled["cancel_requested"] is True
        # GET observation and cancel POST are not one transaction: a newer valid
        # sealed checkpoint may be accepted between them. The cancel response is
        # the committed boundary; everything it has acknowledged must remain stable.
        checkpoint_at_cancel = cancelled["last_valid_result"]
        assert checkpoint_at_cancel is not None
        boundary_scenario = checkpoint_at_cancel["scenario"]
        observed_scenarios[boundary_scenario["scenario_id"]] = deepcopy(boundary_scenario)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            stopped = client.get(API + f"/jobs/{job['job_id']}").json()
            if stopped["state"] not in {"queued", "running"}:
                break
            time.sleep(.05)
        assert stopped["state"] == "cancelled", stopped
        assert stopped["last_valid_result"] == checkpoint_at_cancel
    with TestClient(create_app(tmp_path, testing=True)) as reopened:
        reopened.get(API + "/session")
        saved_job = reopened.get(API + f"/jobs/{job['job_id']}").json()
        assert saved_job["last_valid_result"] == checkpoint_at_cancel
        for sid, expected_scenario in observed_scenarios.items():
            available = reopened.get(API + f"/cutting/scenarios/{sid}", params={"dataset_id": d})
            assert available.status_code == 200, available.text
            assert available.json() == expected_scenario
