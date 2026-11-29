import json
from decimal import Decimal

import pytest
from conftest import import_dataset

from glassflow.modules.intelligence.nlu.extract import extract
from glassflow.modules.intelligence.nlu.quantities import count_in_text


@pytest.mark.parametrize(("words", "quantity"), [
    ("один прямоугольник стекла", 1),
    ("стоимость одного прямоугольника из стекла", 1),
    ("4 прямоугольников 452 на 275 мм", 4),
    ("три полочки из стекла", 3),
    ("Для полок в двух комнатах одинаковая заготовка. В первую 3 шт. и во вторую ещё 6 шт.", 9),
    ("В первый кабинет две штуки, и во второй кабинет еще три штуки", 5),
    ("Обе группы 510×320 мм: сначала 3 шт., добавьте ещё 7 таких же.", 10),
    ("один кусок 0,391 × 0,267 м", 1),
    ("четыре кусочка из стекла", 4), ("шесть кусочков из стекла", 6),
    ("пять обрезков 452×275 мм", 5), ("три остатка стекла", 3),
    ("четыре одинаковых элемента 410×320 мм", 4),
    ("две детали 310×180 мм из одного остатка стекла", 2),
])
def test_shape_counts_and_explicit_additions(words, quantity):
    actual, _, unresolved = count_in_text(words)
    assert (actual, unresolved) == (quantity, None)


@pytest.mark.parametrize("words", [
    "2±1 прямоугольника", "½ полочки", "три или четыре прямоугольника", "три коробки прямоугольников",
    "за 4 трафарета 452 на 275 мм", "за 4 трафарета из стекла 6 мм",
    "за 4 одинаковых трафарета 452 на 275 мм", "за 4 трафарета из прозрачного стекла",
    "за 4 комплекта по чертежу 452x275 мм", "3 шт. и 4 одинаковых трафарета 452 на 275 мм",
    "обе группы", "обе группы 510×320 мм", "обе группы 510×320 мм: 3 шт. или 7 шт.",
    "2±1 кусочка", "половина обрезка", "три коробки кусков стекла",
    "Число прямоугольников пока то ли четыре, то ли восемь",
    "Нужно между четырьмя и восемью деталями", "между 3 и 9 прямоугольниками",
    "три штуки или во вторую еще шесть штук", "не меньше пяти прямоугольников",
])
def test_unresolved_count_cannot_be_used_as_one_piece(words):
    actual, _, unresolved = count_in_text(words)
    assert actual is None and unresolved


@pytest.mark.parametrize(("text", "expected"), [
    ("Нужна ставка за один квадратный метр прозрачного стекла 4 мм", "4 500 ₸"),
    ("Цена целого листа серого рифленого стекла 8 мм, а не ставка за квадратный метр", "200 000 ₸"),
    ("Цена целого листа стекла бронза 8 мм, а не по квадратуре", "90 000 ₸"),
    ("Нужна цена за квадратный метр серого стекла 8 мм, а не цена целого листа", "20 000 ₸"),
    ("Уголок большой для рамочного фасада: цена в розницу и при покупке не менее 100 штук?", "350 ₸"),
    ("Для ванной зеркало: ваша компания его монтирует?", "Монтаж компания не выполняет"),
    ("Уменьшите стоимость нового заказа на пятнадцать процентов", "Скидок и акций"),
])
def test_stated_price_basis_tiers_and_company_rules(engine, text, expected):
    answer = engine.respond(text)
    assert answer.status == "answered" and expected in answer.answer


def test_rectangular_side_labels_share_unit_and_reject_unsafe_axes(engine):
    answer = engine.respond("Один прямоугольник из стекла 6 мм прозрачного: стороны 61 и 37 см. Без обработки.")
    assert answer.pricing.total == Decimal("1805.60")
    for dims in ["стороны 2±1 и 37 см", "стороны 61 и 2² см"]:
        assert extract(dims).invalid_dimensions, dims
    assert not extract("Количество 2 и 6 мм толщины").dimensions


def test_processing_recap_does_not_add_a_service_and_removal_reuses_the_original_part(engine):
    basic = "Стекло 6 мм прозрачное 310×180 мм, две штуки"
    short = engine.respond(basic + ", еврокромка только по двум коротким сторонам каждой. Сколько за все с обработкой?")
    full = engine.respond(basic + ", с еврокромкой по всему периметру каждой детали.")
    assert short.pricing.total == Decimal("1180.80") and full.pricing.total == Decimal("1676.80")
    partial = engine.respond(basic + " с защитным лаком")
    assert partial.context.unpriced_services
    plain = engine.respond("Оставьте лишь исходное стекло. Никаких дополнительных услуг.", partial.context)
    assert plain.pricing.total == Decimal("892.80")
    assert plain.context.product_id == partial.context.product_id and plain.context.quantity == 2


def test_choice_between_sheet_and_area_needs_resolution(engine):
    first = engine.respond("Цена серого стекла 8 мм? Закупщик пока выбирает между листом и м².")
    assert first.status == "clarification" and "price_basis" in first.missing_parameters
    chosen = engine.respond("По квадратуре.", first.context)
    assert "20 000 ₸" in chosen.answer and chosen.context.product_id == first.context.product_id


def test_shape_quantity_persisted_and_verified_at_imported_rate(client, uploads):
    rate = 8117
    files = []
    for name, contents in uploads:
        if name == "ksm_knowledge_base.json":
            kb = json.loads(contents)
            material = next(p for p in kb["товары"] if p["название"] == "Стекло 6 мм прозрачное")
            material.update({"id": "rectangle-order-test", "цена_за_м2_тг": rate})
            contents = json.dumps(kb, ensure_ascii=False).encode()
        files.append((name, contents))
    ds = import_dataset(client, files)
    scope = {key: ds[key] for key in ("dataset_id", "kb_version")}
    text = "Какая сумма за 4 прямоугольников 452 на 275 мм из материала Стекло 6 мм прозрачное? Никакой обработки."
    turn_args = scope | {"allow_ai": False, "inventory_mode": "none"}
    reply = client.post("/api/v1/assistant/turns", json=turn_args | {"text": text})
    assert reply.status_code == 200, reply.text
    turn = reply.json()
    one = Decimal("0.452") * Decimal("0.275") * rate
    total = (4 * one).quantize(Decimal(".01"))
    quote = turn["quote"]
    assert quote["catalog_product_id"] == "rectangle-order-test" and quote["quantity"] == 4
    assert Decimal(quote["total_tg"]) == total
    rows = [{"id": str(i), "client": text, "manager": f"Итого {price} тг."}
            for i, price in enumerate([one.quantize(Decimal(".01")), total])]
    checks = client.post("/api/v1/quality/batch", json=scope | {"dialogs": rows}).json()["verdicts"]
    assert [v["verdict"] for v in checks] == ["ERROR", "OK"] and Decimal(checks[0]["correct"]) == total
    for row, expected in zip(rows, checks, strict=True):
        assert client.post("/api/v1/quality/check", json=scope | row).json() == expected
    path = "/api/v1/quotes/" + quote["quote_id"]
    confirmed = client.post(path + "/confirm", json={
        "dataset_id": ds["dataset_id"], "expected_revision": 1, "confirmed_by": "local-test",
    })
    assert confirmed.status_code == 200
    persisted = client.get(path, params={"dataset_id": ds["dataset_id"]}).json()
    assert persisted["status"] == "confirmed" and persisted["quantity"] == 4 and Decimal(persisted["total_tg"]) == total
    unresolved = client.post("/api/v1/assistant/turns", json=turn_args | {
        "text": text.replace("прямоугольников", "трафарета"),
    }).json()
    assert unresolved["quote"] is None and "quantity" in unresolved["card"]["missing_parameters"]


def test_group_reference_cannot_confirm_prior_quantity_without_members(client, imported):
    scope = {"dataset_id": imported["dataset_id"], "kb_version": imported["kb_version"],
             "allow_ai": False, "inventory_mode": "none"}
    initial = client.post("/api/v1/assistant/turns", json=scope | {
        "text": "Стекло 6 мм прозрачное, 342х212 мм, 3 штуки, без обработки.",
    }).json()
    pending = client.post("/api/v1/assistant/turns", json=scope | {
        "text": "Обе группы.", "conversation_id": initial["conversation_id"],
    }).json()
    assert pending["quote"] is None and "quantity" in pending["card"]["missing_parameters"]
    path = "/api/v1/quotes/" + initial["quote"]["quote_id"]
    assert client.post(path + "/confirm", json={
        "dataset_id": imported["dataset_id"], "expected_revision": 1, "confirmed_by": "local-test",
    }).status_code == 409


def test_single_cut_piece_with_metric_dimensions_agrees_with_quality_and_confirmation(client, imported):
    scope = {key: imported[key] for key in ("dataset_id", "kb_version")}
    text = "Стекло 4 мм прозрачное, один кусок 0,391 × 0,267 м, без обработки. Что получится по сумме?"
    reply = client.post("/api/v1/assistant/turns", json=scope | {
        "text": text, "allow_ai": False, "inventory_mode": "none",
    }).json()
    expected = (Decimal("0.391") * Decimal("0.267") * 4500).quantize(Decimal(".01"))
    quote = reply["quote"]
    assert quote["quantity"] == 1 and Decimal(quote["total_tg"]) == expected
    assert quote["dimensions"] == {"length_mm": 391, "width_mm": 267}
    check = client.post("/api/v1/quality/check", json=scope | {
        "id": "piece-one", "client": text, "manager": "Цена за деталь 4500 тг.",
    }).json()
    assert check["verdict"] == "ERROR" and Decimal(check["correct"]) == expected
    path = "/api/v1/quotes/" + quote["quote_id"]
    assert client.post(path + "/confirm", json={
        "dataset_id": scope["dataset_id"], "expected_revision": 1, "confirmed_by": "local-test",
    }).status_code == 200


def test_anaphoric_piece_count_revises_original_sku_dimensions_and_edge(client, imported):
    scope = {key: imported[key] for key in ("dataset_id", "kb_version")}
    args = scope | {"allow_ai": False, "inventory_mode": "none"}
    first = client.post("/api/v1/assistant/turns", json=args | {
        "text": "Стекло 6 мм прозрачное 450×370 мм, один кусок с еврокромкой по всему периметру.",
    }).json()
    def correct(text):
        return client.post("/api/v1/assistant/turns", json=args | {
            "text": text, "conversation_id": first["conversation_id"],
        }).json()
    updated = correct("Исправление к этому расчёту: таких одинаковых нужно три, обработка прежняя.")
    original, revised = first["quote"], updated["quote"]
    for key in ("quote_id", "catalog_product_id", "dimensions", "processing"):
        assert revised[key] == original[key]
    assert revised["quantity"] == 3 and Decimal(revised["total_tg"]) == Decimal(3) * Decimal(original["total_tg"])
    path = "/api/v1/quotes/" + original["quote_id"]
    confirm = {"dataset_id": scope["dataset_id"], "confirmed_by": "local-test"}
    assert client.post(path + "/confirm", json=confirm | {"expected_revision": original["revision"]}).status_code == 409
    invalid = correct("Таких же нужно 2±1, обработка прежняя.")
    assert invalid["quote"] is None and "quantity" in invalid["card"]["missing_parameters"]
    assert client.post(path + "/confirm", json=confirm | {"expected_revision": revised["revision"]}).status_code == 409


def test_named_number_of_pieces_alternative_revokes_confirm(client, imported):
    scope = {"dataset_id": imported["dataset_id"], "kb_version": imported["kb_version"],
             "allow_ai": False, "inventory_mode": "none"}
    text = "Стекло 6 мм прозрачное 566×251 мм, без обработки."
    def say(question, **context):
        return client.post("/api/v1/assistant/turns", json=scope | {"text": question} | context).json()
    first = say(text + " Число прямоугольников 3.")
    assert first["quote"]["quantity"] == 3
    unclear = "Число прямоугольников пока то ли четыре, то ли восемь. Какой итог?"
    assert say(text + " " + unclear)["quote"] is None
    later = say(unclear, conversation_id=first["conversation_id"])
    assert later["quote"] is None and "quantity" in later["card"]["missing_parameters"]
    assert client.post("/api/v1/quotes/" + first["quote"]["quote_id"] + "/confirm", json={
        "dataset_id": scope["dataset_id"], "expected_revision": 1, "confirmed_by": "test",
    }).status_code == 409


def test_indeterminate_sheet_or_area_routing(engine):
    first = engine.respond("Рифлёное стекло прозрачное 5 мм. Если пока неизвестно, листами или по площади, "
                           "можно сообщить единственную цену?")
    assert first.status == "clarification" and "price_basis" in first.missing_parameters
    answer = engine.respond("По площади.", first.context)
    assert answer.status == "answered" and "40 000 ₸" in answer.answer


def test_two_rooms_sum_and_scope_of_edge_processing(engine):
    grouped = engine.respond("Стекло 6 мм прозрачное 510×302 мм, без обработки. Для одного кабинета 2 шт., "
                             "для другого ещё 7 шт. Какая сумма за обе группы?")
    assert grouped.context.quantity == 9 and grouped.pricing.total == Decimal("11089.44")
    selective = engine.respond("Стекло 4 мм прозрачное: 2 шт. 640×255 мм. Еврокромка по двум коротким "
                               "сторонам у каждой. Нужна единая цена с этой обработкой.")
    assert selective.context.quantity == 2 and selective.context.selected_sides == ("short",)
    assert selective.pricing.total == Decimal("1774.80")
    repeated = engine.respond("Нужна единая цена с этой обработкой.", selective.context)
    assert repeated.pricing.total == selective.pricing.total
    unpriced = engine.respond("Стекло 4 мм прозрачное 640×255 мм с этой обработкой.")
    assert unpriced.context.unpriced_services
    for expected_count, phrase in [(2, "обеих деталей"), (3, "каждой детали")]:
        complete = engine.respond(f"Стекло 6 мм прозрачное 690×245 мм, {expected_count} шт. Еврокромка нужна "
                                  f"вдоль всего периметра {phrase}. Назовите общую стоимость.")
        assert complete.context.quantity == expected_count and complete.context.edge_sides == "all"
        assert complete.pricing.total == expected_count * Decimal("2100.40")
    disagreement = engine.respond("Стекло 6 мм прозрачное 690×245 мм, 3 шт. Еврокромка вдоль периметра обеих деталей.")
    assert "quantity" in disagreement.missing_parameters
