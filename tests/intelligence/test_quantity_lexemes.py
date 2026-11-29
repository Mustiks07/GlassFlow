"""Maximal quantity spans must stay intact across Unicode normalization, HTTP and persistence."""

import itertools
import json
from decimal import Decimal

import pytest
from conftest import import_dataset

from glassflow.modules.intelligence.nlu.quantities import contextual_count, count_in_text

from .test_night_semantics import client as _client

client = _client


def test_quantifier_anchors_reject_whole_unsupported_operands():
    for (a, b), operator, space, frame in itertools.product(
        [(2, 3), (5, 7)], "±~≈÷⁄∕/∼:≤@", ["", " "], ["Нужно {} шт.", "Количество: {}."]
    ):
        expression = f"{a}{space}{operator}{space}{b}"
        value, source, invalid = count_in_text(frame.format(expression))
        assert value is None and source == invalid and expression in invalid
    for expression in ("½", "1⁄2", "2²", "¹⁄₂", "две~три", "три÷четыре", "2±"):
        for frame in ("Нужно {} детали.", "Количество: {}."):
            assert count_in_text(frame.format(expression))[2], (frame, expression)
    for expression in ("2²", "½", "2 ∕ 3", "двадцать две~тридцать три"):
        assert contextual_count("Нет, " + expression, pending=False)[2]
        assert count_in_text(expression + " фиксатора", "Фиксатор стандартный")[2]


@pytest.mark.parametrize(
    ("text", "expected", "invalid"),
    [
        ("одна сотня деталей", 100, False),
        ("две сотни деталей", 200, False),
        ("Количество: две сотни.", 200, False),
        ("три неизвестных детали", 3, False),
        ("две пары одинаковых деталей", 4, False),
        ("Количество: три флакона.", None, True),
        ("Количество: 2abc.", None, True),
        ("Количество: 6%.", None, True),
        ("Количество: 11. Пожалуйста, укажите стоимость.", 11, False),
        ("Количество: 2, три.", None, True),
        ("4 @ шт.", None, True),
        ("2abc штуки", None, True),
        ("%3 штуки", None, True),
        ("AB22-15 шт", None, False),
        ("Количество:3шт.", 3, False),
        ("Четыре экземпляра.", 4, False),
        ("Нужно 2 ед.", 2, False),
        ("Шесть единиц.", 6, False),
        ("Количество: две с третью.", None, True),
        ("Не меньше пяти штук.", None, True),
        ("Больше чем 4 изделия.", None, True),
        ("пара коробок деталей", None, True),
        ("нужно три гросса деталей", None, True),
        ("Количество: 2 000 шт.", 2000, False),
        ("2,0 шт.", 2, False),
        ("Полкодержатель 13x15x14 мм — 17 шт.", 17, False),
        ("Стекло 6 мм 500×400, 2 шт.", 2, False),
        ("450×370 стекло 6 мм прозрачное", None, False),
        ("Цена 8 037 ₸/м²", None, False),
        ("DS-100-12", None, False),
        ("от 100 шт. оптовый тариф", None, False),
        ("Деталь 450×370 мм.", None, False),
    ],
)
def test_count_lexemes_distinguish_quantities_from_other_roles(text, expected, invalid):
    count, _, unresolved = count_in_text(text)
    assert count == expected and bool(unresolved) == invalid


@pytest.mark.parametrize(
    "expression",
    [
        "2±1 шт.",
        "½ штуки.",
        "1⁄2 штуки.",
        "2~3 штуки.",
        "Количество: 2².",
        "Количество: 2%.",
        "Не меньше пяти штук.",
    ],
)
def test_ambiguous_numeric_forms_withdraw_only_draft_and_can_be_resolved(client, imported, expression):
    scope = {k: imported[k] for k in ("dataset_id", "kb_version")} | {"allow_ai": False}

    def post(text, conversation=None):
        body = scope | {"text": text}
        if conversation:
            body["conversation_id"] = conversation
        response = client.post("/api/v1/assistant/turns", json=body)
        response.raise_for_status()
        return response.json()

    material = "Стекло 6 мм прозрачное 450×370 мм без обработки. "
    first = post(material + "Нужно " + expression)
    assert (
        first["quote"] is None
        and first["status"] == "clarification"
        and first["card"]["missing_parameters"] == ["quantity"]
    )
    valid = post(material + "Нужно две штуки.")
    draft = valid["quote"]
    path = "/api/v1/quotes/" + draft["quote_id"]
    second = post(expression, valid["conversation_id"])
    assert second["quote"] is None and second["card"]["missing_parameters"] == ["quantity"]
    facts = second["card"]["confirmed_parameters"]
    assert (
        facts["product_id"] == draft["catalog_product_id"]
        and facts["length_mm"] == "450"
        and facts["width_mm"] == "370"
    )
    assert "quantity" not in facts and facts["processing"] == "none"
    assert client.get(path, params={"dataset_id": scope["dataset_id"]}).json()["status"] == "superseded"
    confirm = {"dataset_id": scope["dataset_id"], "expected_revision": 1, "confirmed_by": "numeric-test"}
    assert client.post(path + "/confirm", json=confirm).status_code == 409
    assert (
        client.post(
            path + "/revise", json={"dataset_id": scope["dataset_id"], "expected_revision": 1, "changes": {}}
        ).status_code
        == 409
    )
    resolved = post("Точно три штуки.", valid["conversation_id"])["quote"]
    assert (
        resolved["quote_id"] == draft["quote_id"] and resolved["revision"] == 2 and resolved["quantity"] == 3
    )
    assert Decimal(resolved["total_tg"]) == 3996
    assert client.post(path + "/confirm", json=confirm | {"expected_revision": 2}).status_code == 200


def test_spoken_hundred_is_not_a_default_one_quote(client, imported):
    scope = {k: imported[k] for k in ("dataset_id", "kb_version")}
    text = "Стекло 6 мм прозрачное 450×370 мм без обработки. Нужна одна сотня деталей."
    reply = client.post("/api/v1/assistant/turns", json=scope | {"allow_ai": False, "text": text}).json()
    quote = reply["quote"]
    assert quote["quantity"] == 100 and quote["total_tg"] == "133200.00"
    path = "/api/v1/quotes/" + quote["quote_id"]
    assert client.get(path, params={"dataset_id": scope["dataset_id"]}).json()["quantity"] == 100
    assert (
        client.post(
            path + "/confirm",
            json={"dataset_id": scope["dataset_id"], "expected_revision": 1, "confirmed_by": "lexeme"},
        ).status_code
        == 200
    )


@pytest.mark.parametrize("axis", ["½ м", "1⁄2м", "2²см", "2±1см", "3 ~ 4 см"])
def test_source_axes_cannot_publish_a_numeric_prefix_or_suffix(client, imported, axis):
    from glassflow.modules.intelligence.nlu.extract import extract_dimensions

    for pair in [f"{axis}×370мм", f"370мм×{axis}", f"длина {axis}, ширина 370 мм"]:
        values, _, invalid = extract_dimensions(pair)
        assert not values and invalid, pair
    scope = {k: imported[k] for k in ("dataset_id", "kb_version")} | {"allow_ai": False}
    material = "Стекло 6 мм прозрачное, одна деталь без обработки. "
    previous = client.post("/api/v1/assistant/turns", json=scope | {"text": material + "0,5м×370мм"}).json()
    draft = previous["quote"]
    assert draft["total_tg"] == "1480.00" and (
        previous["card"]["confirmed_parameters"]["length_mm"],
        previous["card"]["confirmed_parameters"]["width_mm"],
    ) == ("500", "370")
    answer = client.post(
        "/api/v1/assistant/turns",
        json=scope | {"text": f"Поправка: {axis}×370мм", "conversation_id": previous["conversation_id"]},
    ).json()
    assert answer["quote"] is None and "dimensions_invalid" in answer["card"]["missing_parameters"], answer[
        "answer"
    ]
    path = "/api/v1/quotes/" + draft["quote_id"]
    assert client.get(path, params={"dataset_id": scope["dataset_id"]}).json()["status"] == "superseded"
    assert (
        client.post(
            path + "/confirm",
            json={"dataset_id": scope["dataset_id"], "expected_revision": 1, "confirmed_by": "decimal"},
        ).status_code
        == 409
    )


def test_quality_uses_the_same_source_quantities_as_the_order(client, imported):
    scope = {k: imported[k] for k in ("dataset_id", "kb_version")}
    material = "Стекло 6 мм прозрачное 450×370 мм без обработки. "
    rows = [
        {"id": "unresolved", "client": material + "Количество: 2². Итого?", "manager": "Стоимость 29304 тг."},
        {
            "id": "hundred",
            "client": material + "Нужна одна сотня деталей. Итого?",
            "manager": "Стоимость 133200 тг.",
        },
        {
            "id": "single-wrong",
            "client": material + "Нужна одна сотня деталей. Итого?",
            "manager": "Стоимость 1332 тг.",
        },
    ]
    result = client.post("/api/v1/quality/batch", json=scope | {"dialogs": rows})
    result.raise_for_status()
    for row, verdict, expected in zip(
        rows, result.json()["verdicts"], ["NEEDS_REVIEW", "OK", "ERROR"], strict=True
    ):
        single = client.post("/api/v1/quality/check", json=scope | row)
        assert single.json() == verdict and verdict["verdict"] == expected, verdict
    assert Decimal(result.json()["verdicts"][-1]["correct"]) == 133200


def test_hardware_name_bound_amount_is_checked_before_model_tools(client, imported):
    from .test_post_provenance import set_runtime

    mock = set_runtime(client, [], max_tool_iterations=4, max_retries=0)
    scope = {key: imported[key] for key in ("dataset_id", "kb_version")}
    result = client.post(
        "/api/v1/assistant/turns",
        json=scope
        | {
            "text": "Нужно 2² полкодержателя 19×15×16 мм, посчитайте стоимость.",
            "allow_ai": True,
            "execution_mode": "model_first",
        },
    ).json()
    assert result["quote"] is None and result["card"]["missing_parameters"] == ["quantity"], result["answer"]
    assert result["origin"] == "deterministic" and result["model_call_count"] == 0 and not mock.requests


@pytest.mark.parametrize(
    ("rate", "count", "words"),
    [
        (8000, 1, "одна заготовка"),
        (7103, 3, "три прямоугольные заготовки"),
        (8251, 3, "три одинаковых куска"),
    ],
)
def test_counted_workpiece_before_material_prices_and_confirms_on_imported_terms(
    client, uploads, rate, count, words
):
    files = []
    for filename, content in uploads:
        if filename == "ksm_knowledge_base.json":
            kb = json.loads(content)
            for product in kb["товары"]:
                if product["название"] == "Стекло 6 мм прозрачное":
                    product["цена_за_м2_тг"] = rate
                    product["id"] = f"piece-material-{rate}"
            content = json.dumps(kb, ensure_ascii=False).encode()
        files.append((filename, content))
    ds = import_dataset(client, files)
    scope = {key: ds[key] for key in ("dataset_id", "kb_version")}
    question = f"Во сколько выйдет {words} Стекло 6 мм прозрачное 56,8 на 32,5 сантиметра, без обработки?"
    expected = (Decimal("0.568") * Decimal("0.325") * rate * count).quantize(Decimal("0.01"))
    response = client.post(
        "/api/v1/assistant/turns", json=scope | {"text": question, "allow_ai": False}
    ).json()
    rows = [
        {"id": str(i), "client": question, "manager": f"Стоимость {money} тг."}
        for i, money in enumerate([expected, rate])
    ]
    batch = client.post("/api/v1/quality/batch", json=scope | {"dialogs": rows}).json()["verdicts"]
    actual = (response["status"], [v["verdict"] for v in batch])
    assert actual == ("answered", ["OK", "ERROR"]), (response["answer"], actual)
    assert Decimal(batch[1]["correct"]) == expected
    for row, verdict in zip(rows, batch, strict=True):
        assert client.post("/api/v1/quality/check", json=scope | row).json() == verdict
    draft = response["quote"]
    assert draft["quantity"] == count and Decimal(draft["total_tg"]) == expected
    assert draft["catalog_product_id"] == f"piece-material-{rate}"
    path = "/api/v1/quotes/" + draft["quote_id"]
    assert (
        Decimal(client.get(path, params={"dataset_id": scope["dataset_id"]}).json()["total_tg"]) == expected
    )
    assert (
        client.post(
            path + "/confirm",
            json={
                "dataset_id": scope["dataset_id"],
                "expected_revision": 1,
                "confirmed_by": "cut-piece-test",
            },
        ).status_code
        == 200
    )


@pytest.mark.parametrize(
    ("phrase", "quantity", "unresolved"),
    [
        ("одна заготовка Стекло 6 мм", 1, False),
        ("две одинаковые заготовки из стекла", 2, False),
        ("пять заготовок — материал стекло", 5, False),
        ("одна панель стекла", 1, False),
        ("три прямоугольные пластины из стекла", 3, False),
        ("два полотна зеркала", 2, False),
        ("три коробки заготовок стекла", None, True),
        ("Количество: две упаковки заготовок", None, True),
        ("2±1 заготовки Стекло 6 мм", None, True),
        ("½ заготовки стекла", None, True),
        ("пять или семь заготовок из стекла", None, True),
    ],
)
def test_material_after_counted_workpiece_does_not_extend_quantity(phrase, quantity, unresolved):
    value, _, invalid = count_in_text(phrase)
    assert value == quantity and bool(invalid) == unresolved
