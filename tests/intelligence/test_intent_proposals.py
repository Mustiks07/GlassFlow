"""Typed proposal boundary with scripted provider, NOT a live model quality test."""

from sqlalchemy import func, select

from glassflow.core.models import ObjectRow
from glassflow.modules.cutting.models import CutReservation
from glassflow.modules.intelligence.intent_proposals import operation_list
from glassflow.modules.intelligence.providers.policy import AIProfile, MemoryLedger, ModelRef, ResilientClient
from glassflow.modules.intelligence.providers.settings import AIRuntime

from . import test_intent_plans_runtime
from .fakes import ScriptedProvider, reply, tool_call

post = test_intent_plans_runtime.post
runtime = test_intent_plans_runtime.runtime


def body(dataset_id, allow_ai=False):
    return dict(dataset_id=dataset_id, customer_ref="intent-customer", operator="manager-A",
        request_text="Два обычных прозрачных стекла 6 мм 450х370 мм, евро-кромка по всем сторонам. Покажи два варианта и зарезервируй после подтверждения.",
        requested_goal="reserve", compare_variants=True, allow_ai=allow_ai)


def runtime_with_script(app, responses, monkeypatch):
    intelligence = app.state.refresh_intelligence()
    provider = ScriptedProvider(responses)
    profile = AIProfile(primary=ModelRef(provider="gemini", model_id="gemini-3.8-flash"),
                        fallbacks=[], max_retries=0, turn_deadline_s=5)
    client = ResilientClient(profile=profile, providers={"gemini:gemini-3.8-flash": provider},
        ledger=MemoryLedger(), prompt_version="proposal-scripted-test")
    intelligence.runtime = AIRuntime(profile, client, "available", None)
    monkeypatch.setattr(app.state, "refresh_intelligence", lambda: intelligence)
    return provider


def test_offline_proposal_creates_same_typed_workflow_without_any_effect(runtime):
    client, app, d, _, _ = runtime
    proposal = post(client, "/assistant/intent-proposals", body(d), key="offline-proposal")
    assert proposal["origin"] == "deterministic" and proposal["model_call_count"] == 0
    assert proposal["draft"]["steps"] == operation_list("reserve", True)
    assert proposal["draft"]["line_refs"] == ["line-1"]
    with app.state.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(CutReservation)) == 0
        assert session.scalar(select(func.count()).select_from(ObjectRow).where(ObjectRow.kind == "basket")) == 0
    create = dict(dataset_id=d, customer_ref=proposal["customer_ref"], operator=proposal["operator"],
        request_text=proposal["request_text"], goal=proposal["draft"]["goal"], compare_variants=True,
        proposal_ref=proposal["proposal_id"])
    plan = post(client, "/assistant/intent-plans", create)
    assert plan["proposal_origin"] == "deterministic" and plan["model_call_count"] == 0
    assert [step["operation"] for step in plan["steps"]] == proposal["draft"]["steps"]
    assert plan["basket_id"] is None


def test_model_typed_proposal_is_verified_replayed_and_requires_human_execution(runtime, monkeypatch):
    client, app, d, _, _ = runtime
    declaration = dict(goal="reserve", compare_variants=True, line_refs=["line-1"], missing_line_ids=[],
                       steps=operation_list("reserve", True))
    provider = runtime_with_script(app, [reply(tool_call("submit_intent_plan", declaration))], monkeypatch)
    proposal = post(client, "/assistant/intent-proposals", body(d, True), key="model-proposal")
    assert proposal["origin"] == "model" and proposal["model_call_count"] == 1
    assert post(client, "/assistant/intent-proposals", body(d, True), key="model-proposal") == proposal
    assert len(provider.requests) == 1
    create = dict(dataset_id=d, customer_ref=proposal["customer_ref"], operator=proposal["operator"],
        request_text=proposal["request_text"], goal="reserve", compare_variants=True,
        proposal_ref=proposal["proposal_id"])
    plan = post(client, "/assistant/intent-plans", create)
    assert plan["origin"] == "model_assisted_typed_plan" and plan["proposal_model_call_count"] == 1
    assert plan["model_call_count"] == 0  # Execution API did not call a model again.
    assert plan["total_tg"] == "3976.00" and plan["basket_id"] is None
    post(client, "/assistant/intent-plans", create | dict(request_text="Changed"), status=409)
    post(client, "/assistant/intent-plans", create | dict(customer_ref="other"), status=409)


def test_arbitrary_commands_or_wrong_refs_from_model_fall_back_without_effects(runtime, monkeypatch):
    client, app, d, _, _ = runtime
    malicious = dict(goal="reserve", compare_variants=True, line_refs=["foreign-line"], missing_line_ids=[],
                     steps=["execute_sql"])
    runtime_with_script(app, [reply(tool_call("submit_intent_plan", malicious))], monkeypatch)
    proposal = post(client, "/assistant/intent-proposals", body(d, True))
    assert proposal["origin"] == "fallback" and proposal["rejection_code"] == "invalid_declaration"
    assert proposal["draft"]["line_refs"] == ["line-1"]
    assert proposal["model_call_count"] == 1
    assert "execute_sql" not in str(proposal["draft"])
    with app.state.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(CutReservation)) == 0
