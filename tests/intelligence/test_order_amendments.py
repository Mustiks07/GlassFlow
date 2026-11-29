"""Public HTTP and SQLite coverage for quantity amendments and scope-preserving basket totals."""

import json

import pytest
from conftest import import_dataset

from .test_night_semantics import client as _client

client = _client


def test_quantity_first_basket_and_single_undecided_rate(client, uploads):
    changed = []
    for name, content in uploads:
        if name == "ksm_knowledge_base.json":
            kb = json.loads(content)
            for index, product in enumerate(kb["товары"]):
                product["id"] = f"transfer-sku-{index}"
                if product["название"] in {"Стекло 4 мм прозрачное", "Стекло 6 мм прозрачное"}:
                    product["цена_за_м2_тг"] = 4602 if "4 мм" in product["название"] else 8106
            content = json.dumps(kb, ensure_ascii=False).encode()
        changed.append((name, content))
    scope = {
        key: value
        for key, value in import_dataset(client, changed).items()
        if key in {"dataset_id", "kb_version"}
    }
    text = "Сложите детали без обработки: 3 шт. 615×372 мм (Стекло 6 мм прозрачное) плюс 2 шт. 403×281 мм (Стекло 4 мм прозрачное)."
    reply = client.post("/api/v1/assistant/turns", json=scope | {"text": text, "allow_ai": False}).json()
    assert reply["card"]["intent"] == "basket_quote" and reply["quote"] is None
    assert reply["status"] == "answered" and "6 605,76" in reply["answer"]
    cases = [
        {"id": "a", "client": text, "manager": "Итого 6605.76 тг."},
        {"id": "b", "client": text, "manager": "Итого 521.14 тг."},
    ]
    results = client.post("/api/v1/quality/batch", json=scope | {"dialogs": cases}).json()["verdicts"]
    for case, row, expected in zip(cases, results, [("OK", None), ("ERROR", "6605.76")]):
        assert client.post("/api/v1/quality/check", json=scope | case).json() == row
        assert (row["verdict"], row["correct"]) == expected
        assert len({ref["record_id"] for ref in row["evidence"]}) == 2
    basis = (
        "Укажите единственную цену серого стекла 8 мм. Договор по листам или по квадратуре ещё согласуется."
    )
    pending = client.post("/api/v1/assistant/turns", json=scope | {"text": basis, "allow_ai": False}).json()
    assert pending["quote"] is None and pending["card"]["missing_parameters"] == ["price_basis"]
    assert "лист" in pending["clarification"] and "квадрат" in pending["clarification"]
    answer = client.post(
        "/api/v1/assistant/turns",
        json=scope
        | {"text": "По квадратуре.", "allow_ai": False, "conversation_id": pending["conversation_id"]},
    ).json()
    assert answer["card"]["catalog_product_id"] == pending["card"]["catalog_product_id"]
    assert answer["card"]["confirmed_parameters"]["price_basis"] == "per_m2" and "20 000" in answer["answer"]


@pytest.mark.parametrize("already_confirmed", [False, True])
def test_elliptical_correction_has_scoped_draft_effect(client, uploads, already_confirmed):
    changed = []
    for name, content in uploads:
        if name == "ksm_knowledge_base.json":
            kb = json.loads(content)
            material = next(p for p in kb["товары"] if p["название"] == "Стекло 6 мм прозрачное")
            material.update(id="scoped-six", цена_за_м2_тг=8037)
            content = json.dumps(kb, ensure_ascii=False).encode()
        changed.append((name, content))
    imported = import_dataset(client, changed)
    scope = {key: imported[key] for key in ("dataset_id", "kb_version")}

    def say(text, conversation=None):
        payload = scope | {"text": text, "allow_ai": False}
        if conversation:
            payload["conversation_id"] = conversation
        response = client.post("/api/v1/assistant/turns", json=payload)
        response.raise_for_status()
        return response.json()

    ordered = say("Стекло прозрачное 6 мм, 52 штуки 724×456 мм, без кромки.")
    previous = ordered["quote"]
    assert previous["quantity"] == 52 and previous["total_tg"] == "137975.10"
    path = "/api/v1/quotes/" + previous["quote_id"]
    confirm = {"dataset_id": scope["dataset_id"], "expected_revision": 1, "confirmed_by": "native-regression"}
    if already_confirmed:
        assert client.post(path + "/confirm", json=confirm).status_code == 200
    conversation = ordered["conversation_id"]
    for question in ("А какой у вас адрес?", "Вы работаете с двух до восьми?"):
        aside = say(question, conversation)
        assert aside["quote"] is None and aside["card"]["confirmed_parameters"]["quantity"] == "52"
    other = say("Стекло прозрачное 6 мм, 5 штук 400×300 мм, без кромки.")["quote"]
    uncertain = say("Нет, две или восемь — пока не сверил.", conversation)
    assert uncertain["quote"] is None and uncertain["card"]["missing_parameters"] == ["quantity"]
    persisted = client.get(
        "/api/v1/assistant/conversations/" + conversation, params={"dataset_id": scope["dataset_id"]}
    ).json()["context"]
    assert (
        persisted["product_id"] == previous["catalog_product_id"]
        and persisted["length_mm"] == "724"
        and persisted["width_mm"] == "456"
    )
    assert "quantity" not in persisted and persisted["processing"] == "none"
    old = client.get(path, params={"dataset_id": scope["dataset_id"]}).json()
    assert old["status"] == ("confirmed" if already_confirmed else "superseded")
    for changes in ({}, {"processing": {"kind": "none"}}):
        assert (
            client.post(
                path + "/revise",
                json={"dataset_id": scope["dataset_id"], "expected_revision": 1, "changes": changes},
            ).status_code
            == 409
        )
    if not already_confirmed:
        assert client.post(path + "/confirm", json=confirm).status_code == 409
    else:
        assert client.post(path + "/confirm", json=confirm).status_code == 200
    assert say("Какой адрес?", conversation)["quote"] is None
    fixed = say("Нет, я имел в виду восемь.", conversation)["quote"]
    assert (
        fixed["catalog_product_id"] == previous["catalog_product_id"]
        and fixed["quantity"] == 8
        and fixed["dimensions"] == previous["dimensions"]
    )
    assert (
        fixed["total_tg"] == "21226.94"
        and fixed["revision"] == 2
        and fixed["quote_id"] == previous["quote_id"]
    )
    assert client.post(path + "/confirm", json=confirm | {"expected_revision": 2}).status_code == 200
    unaffected = client.get(
        "/api/v1/quotes/" + other["quote_id"], params={"dataset_id": scope["dataset_id"]}
    ).json()
    assert unaffected["status"] == "calculated" and unaffected["quantity"] == 5


def test_scoped_ambiguous_amendment_short_circuits_configured_model(client, imported):
    from .test_post_provenance import set_runtime

    scope = {key: imported[key] for key in ("dataset_id", "kb_version")}
    first = client.post(
        "/api/v1/assistant/turns",
        json=scope | {"text": "Стекло 6 мм прозрачное 400×300 мм, 11 штук.", "allow_ai": False},
    ).json()
    provider = set_runtime(client, [], max_tool_iterations=4, max_retries=0)
    correction = client.post(
        "/api/v1/assistant/turns",
        json=scope
        | {
            "text": "2–8, пока не решил",
            "conversation_id": first["conversation_id"],
            "allow_ai": True,
            "execution_mode": "model_first",
        },
    ).json()
    assert (
        correction["origin"] == "deterministic"
        and not correction["cache_hit"]
        and correction["model_call_count"] == 0
    )
    assert (
        correction["card"]["missing_parameters"] == ["quantity"]
        and correction["quote"] is None
        and provider.requests == []
    )


@pytest.mark.parametrize(
    ("text", "expected", "unresolved"),
    [
        ("Нет, я имел в виду восемь", 8, False),
        ("Поправка: 2 или 8", None, True),
        ("три либо пять", None, True),
        ("Нет, восемь процентов", None, False),
        ("Вы работаете с двух до восьми?", None, False),
        ("Не позднее 8 часов", None, False),
    ],
)
def test_bare_count_alters_only_a_scoped_order_amendment(text, expected, unresolved):
    from glassflow.modules.intelligence.nlu.quantities import contextual_count

    value, _, invalid = contextual_count(text, pending=False)
    assert value == expected and bool(invalid) == unresolved


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Измените только количество на 3 штуки. Пересчитайте стоимость, размеры и материал прежние.", 3),
        ("Количество: 3 штуки.", 3),
        ("Новое количество три.", 3),
        ("Поменяйте количество на три.", 3),
        ("Увеличьте количество на 3 штуки.", 5),
        ("Уменьшите количество на один.", 1),
        ("Увеличьте количество до трех штук.", 3),
        ("Уменьшите количество на 3 штуки.", None),
        ("Количество до трёх штук.", None),
    ],
)
def test_quantity_field_assignment_is_distinct_from_relative_adjustment(client, imported, text, expected):
    scope = {key: imported[key] for key in ("dataset_id", "kb_version")} | {"allow_ai": False}
    original = client.post(
        "/api/v1/assistant/turns",
        json=scope | {"text": "Стекло прозрачное 6 мм 450×370 мм, две детали без обработки."},
    ).json()
    initial = original["quote"]
    result = client.post(
        "/api/v1/assistant/turns", json=scope | {"text": text, "conversation_id": original["conversation_id"]}
    ).json()
    path = "/api/v1/quotes/" + initial["quote_id"]
    if expected is None:
        assert result["quote"] is None and "quantity" in result["card"]["missing_parameters"]
        assert (
            client.post(
                path + "/confirm",
                json={
                    "dataset_id": scope["dataset_id"],
                    "expected_revision": 1,
                    "confirmed_by": "quantity-test",
                },
            ).status_code
            == 409
        )
    else:
        quote = result["quote"]
        assert quote and quote["quantity"] == expected and quote["dimensions"] == initial["dimensions"]
        assert quote["catalog_product_id"] == initial["catalog_product_id"] and quote["revision"] == 2
        assert quote["total_tg"] == f"{1332 * expected}.00"
        assert (
            client.get(path, params={"dataset_id": scope["dataset_id"]}).json()["total_tg"]
            == quote["total_tg"]
        )
        assert (
            client.post(
                path + "/confirm",
                json={
                    "dataset_id": scope["dataset_id"],
                    "expected_revision": 2,
                    "confirmed_by": "quantity-test",
                },
            ).status_code
            == 200
        )


def test_delta_has_no_implicit_baseline_from_new_product(client, imported):
    scope = {key: imported[key] for key in ("dataset_id", "kb_version")} | {"allow_ai": False}
    order = client.post(
        "/api/v1/assistant/turns", json=scope | {"text": "Стекло прозрачное 6 мм, 450×370 мм, две детали."}
    ).json()
    question = "Стекло серое 8 мм 450×370 мм. Увеличьте количество на 3 штуки."
    for extra in ({}, {"conversation_id": order["conversation_id"]}):
        result = client.post("/api/v1/assistant/turns", json=scope | {"text": question} | extra).json()
        assert result["quote"] is None and result["card"]["missing_parameters"] == ["quantity"]


def test_negated_adjustment_never_replaces_order_quantity():
    from glassflow.modules.intelligence.nlu.quantities import count_in_text

    for text in ("Не меняйте количество на 3 штуки", "Не увеличивайте количество на три"):
        assert count_in_text(text, previous_quantity=2) == (None, None, None)
