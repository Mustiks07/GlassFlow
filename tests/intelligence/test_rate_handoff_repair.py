"""Replay the two live failure shapes through public HTTP and SQLite with a scripted provider."""

import json

import pytest

from glassflow.modules.intelligence.providers.base import ProviderError

from .conftest import KB_PATH
from .fakes import reply, tool_call
from .test_api import app_client as _app_client
from .test_post_provenance import call, set_runtime

app_client = _app_client
RIBBED = "riflenoe-prozrachnoe-8"
UNIT = "рифленое прозрачное 8 мм за квадратный метр"
PIECE = "Рифлёное стекло прозрачное 8 мм 500×500"
UNIT_DRAFT = "Стоимость рифлёного прозрачного стекла 8 мм за квадратный метр не указана. Передам вопрос менеджеру."
PIECE_DRAFT = ("Стоимость детали из прозрачного рифлёного стекла 8 мм размером 500×500 мм неизвестна: "
               "ставки за квадратный метр в базе нет. Передам параметры менеджеру для расчёта.")


def submit(answer):
    return reply(tool_call("submit_answer", {"answer_ru": answer, "needs_manager": True}))


def calculation(sku, dims):
    return reply(tool_call("calculate_quote", dict(catalog_product_id=sku, length_mm=dims, width_mm=dims,
                 quantity=1 if dims else None, processing="none", edge_sides="unknown", price_basis="auto" if dims else "per_m2")))


@pytest.mark.parametrize("text,draft,sku,dims", [
    (UNIT, UNIT_DRAFT, RIBBED, None),
    (PIECE, PIECE_DRAFT, RIBBED, 500),
    ("Стекло 6 мм прозрачное, 400×400", "Стоимость стекла 6 мм не указана. Уточнит менеджер.", "changed-material-19", 400),
])
def test_accepted_rate_repair_binds_current_catalog_and_counts_original_rejection(app_client, text, draft, sku, dims):
    if sku != RIBBED:
        document = json.loads(KB_PATH.read_bytes())
        product = next(row for row in document["товары"] if row["название"] == "Стекло 6 мм прозрачное")
        product.update(id=sku, цена_за_м2_тг=None)
        app_client.sources.add_kb("ds-a", json.dumps(document, ensure_ascii=False).encode())
    provider = set_runtime(app_client, [calculation(sku, dims), submit(draft), submit("[[quote]]")], max_tool_iterations=4)
    response = call(app_client, text, execution_mode="model_first").json()
    assert response["origin"] == "model" and response["status"] == "manager_handoff", response
    assert response["verifier_reject_count"] == response["verifier_repair_count"] == 1
    assert "цена за квадратный метр в текущей базе не указана" in response["answer"] and "менеджер" in response["answer"]
    assert response["model_call_count"] == len(provider.requests) == 3
    assert [tool.name for tool in provider.requests[-1].tools] == ["submit_answer"]
    rejected, accepted = response["tool_calls"][-2:]
    assert rejected["status"] == "rejected" and rejected["arguments"]["answer_ru"] == draft
    assert accepted["status"] == "ok" and accepted["arguments"]["answer_ru"] == "[[quote]]"


@pytest.mark.parametrize("text,calc,draft,iterations", [
    (UNIT, None, UNIT_DRAFT, 4),
    (UNIT, calculation("steklo-6-prozrachnoe", 500), UNIT_DRAFT, 4),
    (PIECE, calculation(RIBBED, 400), PIECE_DRAFT, 4),
    ("Стекло 6 мм прозрачное 500×500", calculation("steklo-6-prozrachnoe", 500), "Стоимость стекла 6 мм неизвестна.", 4),
    (UNIT, calculation(RIBBED, None), "Стоимость 8 тг. Уточнит менеджер.", 4),
    (UNIT, calculation(RIBBED, None), UNIT_DRAFT + " Доставим завтра.", 4),
    (UNIT, calculation(RIBBED, None), UNIT_DRAFT, 2),
])
def test_only_bound_dimension_false_positive_can_request_one_repair(app_client, text, calc, draft, iterations):
    script = [calc, submit(draft)] if calc else [submit(draft)]
    expected_calls = len(script)
    provider = set_runtime(app_client, [*script, submit("[[quote]]")], max_tool_iterations=iterations)
    response = call(app_client, text, execution_mode="model_first").json()
    assert response["origin"] == "fallback" and response["verifier_repair_count"] == 0
    assert response["verifier_reject_count"] == 1 and len(provider.requests) == expected_calls


@pytest.mark.parametrize("last", [
    submit("[[quote]] Доставим завтра."),
    calculation("steklo-6-prozrachnoe", 500),
    ProviderError("budget", "reserved limit reached"),
    ProviderError("timeout", "test deadline"),
])
def test_repair_cannot_change_quote_add_claims_or_restart_budget(app_client, last):
    provider = set_runtime(app_client, [calculation(RIBBED, None), submit(UNIT_DRAFT), last, submit("[[quote]]")],
                           max_tool_iterations=4, max_retries=0)
    result = call(app_client, UNIT, execution_mode="model_first").json()
    assert result["origin"] == "fallback" and result["status"] == "manager_handoff"
    assert result["verifier_repair_count"] == 0 and result["verifier_reject_count"] >= 1
    assert len(provider.requests) == 3 and "Доставим" not in result["answer"]

