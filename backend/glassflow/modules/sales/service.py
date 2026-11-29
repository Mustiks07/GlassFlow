import csv
import hashlib
import io
import json
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlsplit

from pydantic import ValidationError
from sqlalchemy import select

from glassflow.contracts.crm import Buyer, BuyerApplicationEvidence, SaleCard
from glassflow.core.errors import AppError
from glassflow.core.models import ObjectRow, now, uid
from glassflow.core.uow import audit, canonical_hash, get_object
from glassflow.modules.platform.imports import dataset, records
from glassflow.modules.sales.matching import match_buyers, snapshot_hash

BUYER_FIELDS = ["name", "city", "category", "url", "why", "source_url", "score"]
CATEGORIES = {
    "мебельная фабрика",
    "дизайн-студия",
    "строительная компания",
    "окна и двери",
    "магазин",
    "торговый центр",
    "кафе или ресторан",
    "салон",
    "другое",
}


def normalized_name(value):
    return re.sub(r"\W+", "", value.casefold())


def public_url(value):
    p = urlsplit(value)
    return (
        p.scheme in {"http", "https"}
        and bool(p.hostname)
        and "." in p.hostname
        and not p.username
        and not p.password
    )


def import_buyers(session, dataset_id, csv_bytes, evidence_bytes, correlation):
    dataset(session, dataset_id)
    errors = []
    try:
        reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig"), newline=""), strict=True)
        if reader.fieldnames != BUYER_FIELDS:
            raise ValueError("Expected exact buyer columns")
        raw = list(reader)
        payload = json.loads(evidence_bytes.decode("utf-8-sig"))
        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("records"), list)
            or not payload.get("dedupe_policy")
        ):
            raise ValueError("Expected evidence records and dedupe_policy")
        evidence = payload["records"]
    except (UnicodeError, ValueError, csv.Error):
        raise AppError(
            422, "BUYER_FORMAT_INVALID", "Нужны точный CSV покупателей и evidence records/dedupe_policy."
        ) from None
    if len(raw) != 50:
        errors.append("Нужно ровно 50 организаций")
    buyers, names, entities = [], set(), set()
    material_ids = {r.public_id for r in records(session, dataset_id, "materials")}
    for index, row in enumerate(raw, 2):
        try:
            if None in row or any(v is None or not v.strip() for v in row.values()):
                raise ValueError()
            if not re.fullmatch(r"\d+", row["score"]):
                raise ValueError()
            buyer = Buyer(**{**row, "score": int(row["score"])})
            if (
                buyer.category not in CATEGORIES
                or not public_url(buyer.url)
                or not public_url(buyer.source_url)
            ):
                raise ValueError()
            name = normalized_name(buyer.name)
            if name in names:
                errors.append(f"Строка {index}: повтор названия")
            names.add(name)
            matching = [e for e in evidence if isinstance(e, dict) and e.get("name") == buyer.name]
            if len(matching) != 1:
                errors.append(f"Строка {index}: нет однозначного evidence")
                match = {}
            else:
                match = matching[0]
            required = [
                "name",
                "city",
                "profile",
                "source_url",
                "checked_at",
                "reviewer",
                "confirmation",
                "entity_id",
            ]
            if not all(isinstance(match.get(k), str) and match[k].strip() for k in required):
                errors.append(f"Строка {index}: неполное evidence")
            elif match["city"] != buyer.city or match["source_url"] != buyer.source_url:
                errors.append(f"Строка {index}: evidence не совпадает с CSV")
            else:
                try:
                    checked = date.fromisoformat(match["checked_at"][:10])
                    if checked > date.today():
                        raise ValueError()
                except ValueError:
                    errors.append(f"Строка {index}: неверная дата проверки")
                if match["entity_id"] in entities:
                    errors.append(f"Строка {index}: дублирующийся организационный объект")
                entities.add(match["entity_id"])
            applications = match.get("applications", [])
            if not isinstance(applications, list):
                errors.append(f"Строка {index}: applications должен быть списком")
            else:
                for raw_application in applications:
                    try:
                        application = BuyerApplicationEvidence.model_validate(raw_application)
                        checked = date.fromisoformat(application.checked_at)
                        if (checked > date.today() or application.checked_at != match.get("checked_at", "")[:10]
                                or application.source_url != match.get("source_url")
                                or not set(application.material_ids) <= material_ids
                                or not public_url(application.source_url)
                                or (application.max_dimensions and (
                                    application.max_dimensions.length_mm < application.min_dimensions.length_mm
                                    or application.max_dimensions.width_mm < application.min_dimensions.width_mm))):
                            raise ValueError()
                    except (ValidationError, ValueError, TypeError):
                        errors.append(f"Строка {index}: неверное основание применения/размера")
            buyer.buyer_id = hashlib.sha256(name.encode("utf8")).hexdigest()[:24]
            buyers.append(buyer.model_dump())
        except (ValidationError, ValueError, TypeError):
            errors.append(f"Строка {index}: неверные поля покупателя")
    if sum(b["city"].casefold() in {"астана", "astana", "г. астана"} for b in buyers) < 30:
        errors.append("Нужно не менее 30 организаций в Астане")
    if len({b["category"] for b in buyers}) < 5:
        errors.append("Нужно не менее 5 разрешенных категорий")
    version = canonical_hash(
        [hashlib.sha256(csv_bytes).hexdigest(), hashlib.sha256(evidence_bytes).hexdigest()]
    )
    row = session.get(ObjectRow, (dataset_id, "buyer_registry", version))
    if row is None:
        row = ObjectRow(
            dataset_id=dataset_id,
            kind="buyer_registry",
            id=version,
            version=0,
            data={
                "buyers": buyers,
                "evidence": payload,
                "errors": errors,
                "created_at": now(),
                "status": "needs_review" if errors else "verified",
                "csv_sha256": hashlib.sha256(csv_bytes).hexdigest(),
                "evidence_sha256": hashlib.sha256(evidence_bytes).hexdigest(),
                "verification": "Проверены полнота и согласованность evidence рецензента; не факт покупки",
            },
        )
        session.add(row)
        audit(session, dataset_id, "buyers.import", version, correlation)
    return {
        "version": version,
        "status": row.data["status"],
        "errors": row.data["errors"],
        "count": len(buyers),
    }


def registry(session, dataset_id, version, require_verified=True):
    row = get_object(session, dataset_id, "buyer_registry", version)
    if require_verified and row.data["status"] != "verified":
        raise AppError(
            409, "BUYERS_NOT_VERIFIED", "Реестр не прошел проверку evidence.", conflicts=row.data["errors"]
        )
    return row


def card_price(length_mm, width_mm, rate, factor):
    factor = Decimal(factor)
    if not Decimal("0.30") <= factor <= Decimal("0.70"):
        raise AppError(422, "FACTOR_OUT_OF_RANGE", "Коэффициент должен быть от 0.30 до 0.70.")
    equivalent = Decimal(length_mm) * Decimal(width_mm) / Decimal(1_000_000) * Decimal(rate)
    value = equivalent * factor
    for places in range(2, 13):
        rounded = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
        if equivalent * Decimal("0.30") <= rounded <= equivalent * Decimal("0.70"):
            return format(rounded, "f")
    raise AppError(422, "PRICE_PRECISION_UNRESOLVED", "Нельзя округлить цену в разрешенных границах.")


def source_plan(session, services, dataset_id, plan_id, revision):
    source = services.sales_source
    if source is None:
        raise AppError(503, "CUTTING_SERVICE_UNAVAILABLE", "Источник утвержденного плана не подключен.")
    plan = source.get_plan(session, dataset_id, plan_id)
    if (
        plan.dataset_id != dataset_id
        or plan.plan_id != plan_id
        or plan.revision != revision
        or plan.status not in {"validated", "committed"}
    ):
        raise AppError(409, "STALE_PLAN", "Нужна финальная проверенная ревизия выбранного плана.")
    validation = source.validate_plan(session, dataset_id, plan)
    if not validation.valid:
        raise AppError(
            409, "INVALID_PLAN", "План не прошел независимую проверку.", conflicts=validation.errors
        )
    return plan


def card_description(remnant, original, material, primary):
    length, width = int(original['длина_мм']), int(original['ширина_мм'])
    condition = 'с дефектом' if remnant.defect else 'без отмеченного дефекта'
    return (
        f"{material['название']}, толщина {material['толщина_мм']} мм. "
        f"Целый исходный остаток {length}×{width} мм, {condition}. Место: {remnant.location_raw}. "
        f"Гипотеза для {primary.name}: {primary.application}. "
        f"Основание: {primary.activity}. Источник: {primary.source_url} (проверено {primary.checked_at}). "
        f"Размерный допуск — инженерное предположение: {primary.dimensions_basis}. "
        f"Ограничения: {' '.join(primary.constraints)}"
    )


def generate_cards(session, body, services, correlation):
    plan = source_plan(session, services, body.dataset_id, body.plan_id, body.plan_revision)
    buyer_registry = registry(session, body.dataset_id, body.buyer_registry_version)
    originals = {r.public_id: r.data for r in records(session, body.dataset_id, "stock")}
    materials = {r.public_id: r.data for r in records(session, body.dataset_id, "materials")}
    used = {p.remnant_id for p in plan.placements if p.remnant_id != "NEW"}
    candidates = []
    for rid in plan.free_original_remnant_ids:
        if rid not in originals or rid in used or rid in {r.remnant_id for r in candidates}:
            continue
        current = services.sales_source.get_remnant(session, body.dataset_id, rid)
        if (
            current.dataset_id == body.dataset_id
            and current.remnant_id == rid
            and current.status == "available"
        ):
            candidates.append(current)
    if len(candidates) < 5:
        raise AppError(
            409,
            "RECOMPUTE_REQUIRED",
            "Меньше пяти целых свободных исходных кусков; нужен совместный пересчет с C2.",
            conflicts=[f"free_original_count:{len(candidates)}", "coverage_delta:requires_C2_comparison"],
        )
    result = []
    for remnant in candidates:
        original = originals[remnant.remnant_id]
        material = materials[original["material_id"]]
        # Contest cards describe the full original piece, never a virtual child or changed measurement.
        if (remnant.dimensions.length_mm, remnant.dimensions.width_mm, remnant.material_id) != (
            int(original["длина_мм"]),
            int(original["ширина_мм"]),
            original["material_id"],
        ):
            raise AppError(
                409, "ORIGINAL_CHANGED", "Замер исходного куска изменился; выберите актуальный снимок."
            )
        length, width = int(original["длина_мм"]), int(original["ширина_мм"])
        top = match_buyers(buyer_registry, remnant, material)[:3]
        if len(top) < 3:
            continue
        price = card_price(length, width, material["цена_нового_стекла_тг_за_м2"], body.factor)
        description = card_description(remnant, original, material, top[0])
        card = SaleCard(
            card_id=uid(),
            dataset_id=body.dataset_id,
            plan_id=plan.plan_id,
            plan_revision=plan.revision,
            remnant_id=remnant.remnant_id,
            remnant_version=remnant.version,
            buyer_registry_version=body.buyer_registry_version,
            factor=body.factor,
            title=f"{material['название']}, {length}×{width} мм",
            price_tg=price,
            description=description,
            target_buyer=top[0].name,
            top3_buyers=[b.name for b in top],
            top3_buyer_ids=[b.buyer_id for b in top],
            buyer_matches=top,
            matching_policy="evidence-v1",
            match_snapshot_hash=snapshot_hash(remnant, body.buyer_registry_version),
            status="ready",
        )
        session.add(
            ObjectRow(
                dataset_id=body.dataset_id,
                kind="sale_card",
                id=card.card_id,
                version=0,
                data=card.model_dump(),
            )
        )
        audit(session, body.dataset_id, "card.create", card.card_id, correlation, plan_revision=plan.revision)
        result.append(card.model_dump())
        if len(result) == 5:
            break
    if len(result) < 5:
        raise AppError(409, "BUYER_MATCHES_REQUIRED", "Нужно пять свободных кусков с тремя доказуемо пригодными покупателями.",
                       conflicts=[f"explainable_cards:{len(result)}"])
    return {"cards": result}


def recheck_card(session, row, services, correlation):
    card = SaleCard.model_validate(row.data)
    if card.status == "stale":
        return card
    stale = False
    try:
        plan = source_plan(session, services, row.dataset_id, card.plan_id, card.plan_revision)
        current = services.sales_source.get_remnant(session, row.dataset_id, card.remnant_id)
        buyer_registry = registry(session, row.dataset_id, card.buyer_registry_version)
        material = next((r.data for r in records(session, row.dataset_id, "materials")
                         if r.public_id == current.material_id), None)
        if material is None:
            raise AppError(409, "MATERIAL_NOT_FOUND", "Материал текущего куска неизвестен.")
        eligible = {m.buyer_id: m for m in match_buyers(buyer_registry, current, material)}
        stale = (
            card.remnant_id not in plan.free_original_remnant_ids
            or current.status != "available"
            or current.version != card.remnant_version
            or card.matching_policy != "evidence-v1"
            or card.match_snapshot_hash != snapshot_hash(current, card.buyer_registry_version)
            or len(card.buyer_matches) != 3
            or any(m.buyer_id not in eligible or m != eligible[m.buyer_id] for m in card.buyer_matches)
            or [m.name for m in card.buyer_matches] != card.top3_buyers
            or [m.buyer_id for m in card.buyer_matches] != card.top3_buyer_ids
        )
    except AppError as exc:
        if exc.status == 503:
            raise
        stale = True
    if stale:
        card.status = "stale"
        card.version += 1
        row.version, row.data = card.version, card.model_dump()
        audit(session, row.dataset_id, "card.stale", card.card_id, correlation, after=card.version)
    return card


def list_cards(session, dataset_id, services, correlation, plan_id=None):
    dataset(session, dataset_id)
    result = []
    for row in session.scalars(
        select(ObjectRow).where(ObjectRow.dataset_id == dataset_id, ObjectRow.kind == "sale_card")
    ):
        if plan_id is None or row.data["plan_id"] == plan_id:
            result.append(recheck_card(session, row, services, correlation))
    return result


def current_matches(session, dataset_id, version, remnant_id, services):
    if services.sales_source is None:
        raise AppError(503, "CUTTING_SERVICE_UNAVAILABLE", "Текущий склад не подключен.")
    remnant = services.sales_source.get_remnant(session, dataset_id, remnant_id)
    if remnant.dataset_id != dataset_id or remnant.remnant_id != remnant_id:
        raise AppError(409, "REMNANT_SCOPE", "Кусок относится к другому набору.")
    material = next((r.data for r in records(session, dataset_id, "materials")
                     if r.public_id == remnant.material_id), None)
    if material is None:
        raise AppError(409, "MATERIAL_NOT_FOUND", "Материал текущего куска неизвестен.")
    return match_buyers(registry(session, dataset_id, version), remnant, material)


def export_working_cards(session, body, services):
    """All-or-nothing CSV from one caller-owned current read snapshot; never writes."""
    from glassflow.modules.platform.exports import SCHEMAS, csv_bytes

    owner = dataset(session, body.dataset_id)
    if owner.mode != 'workspace':
        raise AppError(409, 'WORKSPACE_REQUIRED', 'Для рабочих карточек выберите рабочую копию. Принятый комплект скачивается в разделе прогонов.')
    rows = [get_object(session, body.dataset_id, 'sale_card', ref.card_id, ref.expected_version)
            for ref in body.cards]
    cards = [SaleCard.model_validate(row.data) for row in rows]
    if any(card.dataset_id != body.dataset_id or card.card_id != row.id or card.version != row.version
           or card.status != 'ready' for card, row in zip(cards, rows, strict=True)):
        raise AppError(409, 'STALE_CARD', 'Карточки изменились. Перечитайте их и выберите пять готовых карточек заново.')
    identity = {(card.plan_id, card.plan_revision, card.buyer_registry_version) for card in cards}
    if len(identity) != 1 or len({card.remnant_id for card in cards}) != 5:
        raise AppError(409, 'CARD_SET_MISMATCH', 'Выберите пять разных исходных кусков одного плана, ревизии и реестра покупателей.')
    first = cards[0]
    if services.sales_source is None:
        raise AppError(503, 'CUTTING_SERVICE_UNAVAILABLE', 'Источник подтверждённого плана не подключен.')
    selected = services.sales_source.get_plan(session, body.dataset_id, first.plan_id)
    if selected.status != 'committed':
        raise AppError(409, 'PLAN_CONFIRMATION_REQUIRED', 'Сначала подтвердите выбранную ревизию плана в разделе раскроя.')
    # A committed plan's independent C2 validator does not flush draft statuses.
    plan = source_plan(session, services, body.dataset_id, first.plan_id, first.plan_revision)
    buyers = registry(session, body.dataset_id, first.buyer_registry_version)
    originals = {row.public_id: row.data for row in records(session, body.dataset_id, 'stock')}
    materials = {row.public_id: row.data for row in records(session, body.dataset_id, 'materials')}
    used = {placement.remnant_id for placement in plan.placements if placement.remnant_id != 'NEW'}
    for card in cards:
        current = services.sales_source.get_remnant(session, body.dataset_id, card.remnant_id)
        original = originals.get(card.remnant_id)
        material = materials.get(current.material_id)
        if (not original or not material or current.dataset_id != body.dataset_id
                or current.remnant_id != card.remnant_id or not current.original or current.origin != 'source'
                or current.parent_remnant_id is not None or current.status != 'available'
                or current.active_reservation_id is not None or current.version != card.remnant_version
                or current.material_id != original['material_id']
                or current.dimensions.length_mm != int(original['длина_мм'])
                or current.dimensions.width_mm != int(original['ширина_мм'])
                or card.remnant_id not in plan.free_original_remnant_ids or card.remnant_id in used):
            raise AppError(409, 'STALE_CARD', 'Исходный кусок изменён или занят. Обновите подбор и создайте карточки заново.', conflicts=[card.card_id])
        eligible = {match.buyer_id: match for match in match_buyers(buyers, current, material)}
        if (card.matching_policy != 'evidence-v1'
                or card.match_snapshot_hash != snapshot_hash(current, card.buyer_registry_version)
                or len(card.buyer_matches) != 3 or len(set(card.top3_buyer_ids)) != 3
                or len(set(card.top3_buyers)) != 3
                or [match.buyer_id for match in card.buyer_matches] != card.top3_buyer_ids
                or [match.name for match in card.buyer_matches] != card.top3_buyers
                or card.target_buyer != card.top3_buyers[0]
                or any(match.buyer_id not in eligible or match != eligible[match.buyer_id]
                       for match in card.buyer_matches)):
            raise AppError(409, 'STALE_CARD', 'Пригодность или реестр покупателей изменились. Создайте карточки заново.', conflicts=[card.card_id])
        expected_price = card_price(int(original['длина_мм']), int(original['ширина_мм']),
                                    material['цена_нового_стекла_тг_за_м2'], card.factor)
        if Decimal(card.price_tg) != Decimal(expected_price):
            raise AppError(409, 'STALE_CARD', 'Цена карточки не совпадает с проверенным расчётом. Создайте карточки заново.', conflicts=[card.card_id])
        title = f"{material['название']}, {int(original['длина_мм'])}×{int(original['ширина_мм'])} мм"
        if card.title != title or card.description != card_description(current, original, material, card.buyer_matches[0]):
            raise AppError(409, 'STALE_CARD', 'Описание карточки не соответствует текущему куску и покупателям. Создайте карточки заново.', conflicts=[card.card_id])
    serialized = [{field: ';'.join(card.top3_buyers) if field == 'top3_buyers' else getattr(card, field)
                   for field in SCHEMAS['sale_cards.csv']} for card in cards]
    return csv_bytes('sale_cards.csv', serialized)
