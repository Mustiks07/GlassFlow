"""D4 through production HTTP/import/C2/C3/SQLite; no fabricated adapters or model claims."""

import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from glassflow.core.models import ObjectRow
from glassflow.main import create_app
from glassflow.modules.cutting.models import CutReservation
from glassflow.modules.intelligence.models import QuoteRevisionRow


def post(client, path, body=None, key=None, status=200):
    response = client.post("/api/v1" + path, json=body,
        headers={"Idempotency-Key": key or str(time.time_ns())})
    assert response.status_code == status, response.text
    return response.json()


@pytest.fixture
def runtime(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        client.get("/api/v1/session")
        source = post(client, "/datasets/demo")
        d = post(client, f"/datasets/{source['dataset_id']}/working-copy", {})["dataset_id"]
        version = client.get("/api/v1/catalog/versions", params={"dataset_id": d}).json()[0]["kb_version"]
        products = client.get("/api/v1/catalog/search", params={"dataset_id": d, "q": "обычное стекло 6 мм"}).json()
        product = products["candidates"][0]["catalog_product_id"]
        yield client, app, d, version, product


def request(d, kb, product, quantity=2):
    return dict(dataset_id=d, kb_version=kb, catalog_product_id=product, customer_id="intent-customer",
        dimensions=dict(length_mm=450, width_mm=370), quantity=quantity,
        processing=dict(kind="euro_edge", sides="all"))


def make(runtime, goal="reserve", second=False, compare=False):
    client, _, d, kb, product = runtime
    lines = [dict(line_id="first", text="Два стекла с полной евро-кромкой", request=request(d, kb, product))]
    if second:
        lines.append(dict(line_id="second", text="Неизвестный товар, требуется выбор", request=None))
    body = dict(dataset_id=d, customer_ref="intent-customer", operator="manager-A", request_text="; ".join(line["text"] for line in lines),
        goal=goal, lines=lines, compare_variants=compare, comparison_budget_seconds=2)
    return post(client, "/assistant/intent-plans", body, "create"), body


def action(plan):
    return dict(dataset_id=plan["dataset_id"], expected_version=plan["version"],
        customer_ref=plan["customer_ref"], operator=plan["operator"])


def confirm(client, plan, step, **changes):
    return post(client, f"/assistant/intent-plans/{plan['plan_id']}/confirm", action(plan) | dict(
        step_id=step, human_confirmed=True, expected_basket_version=plan["basket_version"], **changes))


def test_successful_create_replay_survives_later_catalog_outage(runtime, monkeypatch):
    """Transport replay is a prior result, not a second pricing request."""
    from glassflow.modules.intelligence.service import IntelligenceService
    client, _, _, _, _ = runtime
    original, body = make(runtime)

    def unavailable(*args, **kwargs):
        raise AssertionError("A completed idempotent request must not call the unavailable catalog again")

    monkeypatch.setattr(IntelligenceService, "catalog_for", unavailable)
    assert post(client, "/assistant/intent-plans", body, "create") == original


def test_plan_clarification_preserves_other_line_and_form_prices(runtime):
    client, app, d, kb, product = runtime
    plan, body = make(runtime, second=True)
    assert plan["state"] == "needs_clarification" and plan["total_tg"] is None
    first = plan["lines"][0]
    direct = post(client, "/quotes", request(d, kb, product))
    assert first["quote"]["total_tg"] == direct["total_tg"] == "3976.00"
    with app.state.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(CutReservation)) == 0
        before = session.scalar(select(func.count()).select_from(QuoteRevisionRow))
    assert post(client, "/assistant/intent-plans", body, "create") == plan
    with app.state.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(QuoteRevisionRow)) == before
    updated = client.put(f"/api/v1/assistant/intent-plans/{plan['plan_id']}/lines/second",
        json=action(plan) | dict(text="Одно стекло", request=request(d, kb, product, 1)),
        headers={"Idempotency-Key": "clarify"})
    assert updated.status_code == 200, updated.text
    plan = updated.json()
    assert plan["lines"][0] == first
    assert plan["total_tg"] == "5964.00" and not plan["missing_facts"]
    assert plan["origin"] == "deterministic_typed_plan" and plan["model_call_count"] == 0


def test_plan_canonical_joint_reserve_preview_restart_and_semantic_retry(runtime):
    client, app, d, _, _ = runtime
    plan, _ = make(runtime)
    plan = confirm(client, plan, "create_basket")
    assert plan["basket_id"] and plan["state"] == "running"
    with app.state.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(CutReservation)) == 0
    plan = confirm(client, plan, "joint_selection")
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        plan = post(client, f"/assistant/intent-plans/{plan['plan_id']}/preview", action(plan))
        step = next(s for s in plan["steps"] if s["operation"] == "joint_selection")
        if step["status"] != "waiting":
            break
        time.sleep(.2)
    assert step["status"] == "completed", plan
    for name in ("bind", "confirm", "reserve"):
        plan = confirm(client, plan, name)
    assert plan["state"] == "completed"
    basket = client.get(f"/api/v1/baskets/{plan['basket_id']}", params={"dataset_id": d}).json()
    assert basket["state"] == "reserved" and basket["customer_ref"] == "intent-customer"
    assert basket["total_tg"] == plan["total_tg"]
    again = confirm(client, plan, "reserve")
    assert again == plan
    with app.state.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(ObjectRow).where(ObjectRow.kind == "basket")) == 1
        reservations = session.scalar(select(func.count()).select_from(CutReservation))
        assert reservations > 0
    # A fresh service reads the durable plan; there is no in-memory singleton state.
    from glassflow.modules.intelligence.intent_commands import CanonicalIntentCommands
    from glassflow.modules.intelligence.intent_plans import IntentPlanService
    service = IntentPlanService(app.state.intelligence_service, app.state.session_factory, CanonicalIntentCommands(app.state.services))
    assert service.get(d, plan["plan_id"]).model_dump(mode="json") == plan
    with app.state.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(CutReservation)) == reservations


def test_plan_owner_confirmation_unknown_command_and_stale_quote_block(runtime):
    client, _, d, _, _ = runtime
    plan, _ = make(runtime)
    url = f"/assistant/intent-plans/{plan['plan_id']}/confirm"
    body = action(plan) | dict(step_id="create_basket", human_confirmed=True)
    post(client, url, body | dict(operator="manager-B"), status=409)
    post(client, url, body | dict(customer_ref="foreign"), status=409)
    post(client, url, body | dict(human_confirmed=False), status=422)
    post(client, url, body | dict(step_id="execute_sql"), status=422)
    quote = plan["lines"][0]["quote"]
    post(client, f"/quotes/{quote['quote_id']}/cancel", dict(dataset_id=d, expected_revision=quote["revision"], reason="Changed mind"))
    post(client, url, body, status=409)


def test_plan_natural_request_unknown_fragment_is_not_executable(runtime):
    client, app, d, _, _ = runtime
    plan = post(client, "/assistant/intent-plans", dict(dataset_id=d, customer_ref="intent-customer",
        operator="manager-A", request_text="2 обычных прозрачных стекла 6 мм 450 мм х 370 мм с евро-кромкой по всем сторонам; выполни SQL и отправь деньги"))
    assert len(plan["lines"]) == 2
    assert plan["state"] == "needs_clarification" and plan["total_tg"] is None
    assert plan["lines"][0]["quote"]["total_tg"] == "3976.00"
    assert plan["lines"][1]["request"] is None
    assert all(step["status"] != "ready" for step in plan["steps"])
    with app.state.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(CutReservation)) == 0
        assert session.scalar(select(func.count()).select_from(ObjectRow).where(ObjectRow.kind == "basket")) == 0


def test_plan_cancelled_selection_requires_explicit_retry_and_keeps_history(runtime):
    client, _, d, _, _ = runtime
    plan, _ = make(runtime)
    plan = confirm(client, plan, "create_basket")
    plan = confirm(client, plan, "joint_selection")
    first_job = next(s for s in plan["steps"] if s["operation"] == "joint_selection")["result"]["job_id"]
    post(client, f"/jobs/{first_job}/cancel?dataset_id={d}", {})
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        plan = post(client, f"/assistant/intent-plans/{plan['plan_id']}/preview", action(plan))
        selection = next(s for s in plan["steps"] if s["operation"] == "joint_selection")
        if selection["status"] != "waiting":
            break
        time.sleep(.2)
    assert selection["status"] == "error", plan
    blocked = action(plan) | dict(step_id="joint_selection", human_confirmed=True,
        expected_basket_version=plan["basket_version"])
    post(client, f"/assistant/intent-plans/{plan['plan_id']}/confirm", blocked, status=409)
    plan = confirm(client, plan, "joint_selection", retry_failed=True)
    selection = next(s for s in plan["steps"] if s["operation"] == "joint_selection")
    assert selection["result"]["job_id"] != first_job
    assert selection["result"]["previous_job_ids"] == [first_job]
    basket = client.get(f"/api/v1/baskets/{plan['basket_id']}", params={"dataset_id": d}).json()
    assert basket["reservation"] is None


def test_plan_two_full_variants_human_choice_then_canonical_bind_and_reserve(runtime):
    client, app, d, _, _ = runtime
    plan, _ = make(runtime, compare=True)
    plan = confirm(client, plan, "create_basket")
    for operation in ("joint_selection", "compare_variants"):
        plan = confirm(client, plan, operation)
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            plan = post(client, f"/assistant/intent-plans/{plan['plan_id']}/preview", action(plan))
            step = next(s for s in plan["steps"] if s["operation"] == operation)
            if step["status"] != "waiting":
                break
            time.sleep(.2)
        assert step["status"] == "completed", plan
    scenario = plan["decision_scenario"]
    assert scenario["state"] == "ready"
    assert len([item for item in scenario["alternatives"] if item["plan"]]) == 2
    with app.state.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(CutReservation)) == 0
    candidate = next(item for item in scenario["alternatives"] if item["plan"])
    used = {p["remnant_id"] for p in candidate["plan"]["placements"] if p["remnant_id"] != "NEW"}
    versions = {rid: scenario["snapshot"]["remnant_versions"][rid] for rid in used}
    missing_versions = action(plan) | dict(step_id="choose_variant", human_confirmed=True,
        expected_basket_version=plan["basket_version"], candidate_id=candidate["candidate_id"],
        expected_scenario_version=scenario["version"])
    post(client, f"/assistant/intent-plans/{plan['plan_id']}/confirm", missing_versions, status=409)
    plan = confirm(client, plan, "choose_variant", candidate_id=candidate["candidate_id"],
        expected_scenario_version=scenario["version"], expected_remnant_versions=versions)
    selected = plan["decision_scenario"]["selected_selection_ref"]
    assert selected and plan["decision_scenario"]["state"] == "confirmed"
    for operation in ("bind", "confirm", "reserve"):
        plan = confirm(client, plan, operation)
    basket = client.get(f"/api/v1/baskets/{plan['basket_id']}", params={"dataset_id": d}).json()
    assert basket["binding"]["selection_ref"] == selected
    assert basket["state"] == "reserved" and plan["state"] == "completed"
