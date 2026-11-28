"""NEW supply planning using canonical packing and validation; never places supplier orders."""

from decimal import Decimal

from glassflow.contracts.common import Dimensions
from glassflow.contracts.cutting import NewRemnant, Placement
from glassflow.contracts.procurement import ProcurementCatalog, ProcurementPlan, ProposedSheet
from glassflow.core.errors import AppError
from glassflow.core.models import ObjectRow, now, uid
from glassflow.core.uow import audit, canonical_hash, get_object
from glassflow.modules.cutting.domain import Assignment, RemnantSpec, Snapshot
from glassflow.modules.cutting.geometry import validate_plan
from glassflow.modules.cutting.packing import Item, MaxRectsBin
from glassflow.modules.cutting.service import CuttingService
from glassflow.modules.platform.imports import dataset


def catalog(session, dataset_id):
    dataset(session, dataset_id)
    row = session.get(ObjectRow, (dataset_id, "procurement_catalog", "catalog"))
    return ProcurementCatalog.model_validate(row.data) if row else ProcurementCatalog(dataset_id=dataset_id, version=0, formats=[])


def update_catalog(session, body, correlation):
    workspace(session, body.dataset_id)
    current = catalog(session, body.dataset_id)
    if current.version != body.expected_version:
        raise AppError(409, "CATALOG_VERSION_CONFLICT", "Форматы изменились; обновите справочник.")
    snapshot = CuttingService(session).load_snapshot(body.dataset_id)
    if any(f.material_id not in snapshot.materials for f in body.formats):
        raise AppError(422, "UNKNOWN_MATERIAL", "Формат должен ссылаться на существующий материал.")
    value = ProcurementCatalog(dataset_id=body.dataset_id, version=current.version+1,
        formats=body.formats, operator=body.operator, updated_at=now())
    row = session.get(ObjectRow, (body.dataset_id, "procurement_catalog", "catalog"))
    if row is None:
        row = ObjectRow(dataset_id=body.dataset_id, kind="procurement_catalog", id="catalog", version=value.version, data={})
        session.add(row)
    row.version, row.data = value.version, value.model_dump(mode="json")
    audit(session, body.dataset_id, "procurement.catalog", "catalog", correlation, catalog=row.data)
    return row.data


def workspace(session, dataset_id):
    value = dataset(session, dataset_id)
    if value.mode != "workspace":
        raise AppError(409, "WORKSPACE_REQUIRED", "Закупочная потребность ведётся в рабочей копии.")
    return value


def propose(session, body):
    owner = workspace(session, body.dataset_id)
    service = CuttingService(session)
    need = service.new_requirements(body.dataset_id, body.plan_id, body.revision)
    if need.inventory_version != body.inventory_version:
        raise AppError(409, "PROCUREMENT_STOCK_CHANGED", "Склад изменился; обновите потребность NEW.")
    current = catalog(session, body.dataset_id)
    if current.version != body.catalog_version:
        raise AppError(409, "CATALOG_VERSION_CONFLICT", "Форматы изменились; обновите справочник.")
    source = service.load_snapshot(body.dataset_id)
    ids = {pid for r in need.rows for pid in r.part_ids}
    if len(ids) > 1000:
        raise AppError(422, "PROCUREMENT_SCOPE_TOO_LARGE", "Разделите потребность на наборы до тысячи деталей.")
    parts = {pid: source.parts[pid] for pid in ids}
    bins, formats, stock, assignments = {}, {}, {}, []
    unresolved = []
    # Deterministic first-fit decreasing, using the same C2 bin geometry. A feasible
    # proposal is not a minimum sheet count or confirmed vendor availability.
    for part in sorted(parts.values(), key=lambda p: (-p.area, p.part_id)):
        if source.is_tempered(part.material_id):
            ready = next((f for f in current.formats if f.material_id == part.material_id
                and f.ready_tempered_product and (f.dimensions.length_mm, f.dimensions.width_mm) in {
                    (part.length_mm, part.width_mm), (part.width_mm, part.length_mm)}), None)
            if ready is None:
                unresolved.append(part.part_id)
            else:
                sid = f"planned-sheet-{len(stock)+1}"
                formats[sid] = ready
                stock[sid] = RemnantSpec(sid, ready.material_id, ready.dimensions.length_mm,
                    ready.dimensions.width_mm, False, original=False)
                rot = int((part.length_mm, part.width_mm) != (ready.dimensions.length_mm, ready.dimensions.width_mm))
                assignments.append(Assignment(part.part_id, sid, 0, 0, rot))
            continue
        item = Item(part.part_id, part.length_mm, part.width_mm)
        selected = None
        for sid, bin_ in bins.items():
            if formats[sid].material_id == part.material_id and bin_.insert(item):
                selected = sid
                break
        if selected is None:
            available = [f for f in current.formats if f.material_id == part.material_id]
            # Missing purchase prices never fall back to area replacement values.
            all_prices = bool(available) and all(f.price_per_sheet_tg is not None for f in available)
            available.sort(key=lambda f: (Decimal(f.price_per_sheet_tg) if all_prices else
                f.dimensions.length_mm*f.dimensions.width_mm, f.format_id))
            for f in available:
                candidate = MaxRectsBin(f.dimensions.length_mm, f.dimensions.width_mm)
                if not candidate.insert(item):
                    continue
                selected = f"planned-sheet-{len(stock)+1}"
                bins[selected], formats[selected] = candidate, f
                stock[selected] = RemnantSpec(selected, f.material_id, f.dimensions.length_mm,
                    f.dimensions.width_mm, False, original=False)
                break
        if selected is None:
            unresolved.append(part.part_id)
    for sid, bin_ in bins.items():
        assignments.extend(Assignment(key, sid, x, y, rot) for key, x, y, rot in bin_.placed)
    covered = {a.part_id for a in assignments}
    check = validate_plan(Snapshot(body.dataset_id, source.materials, stock,
        {pid: parts[pid] for pid in covered}), assignments)
    if not check.valid:
        raise AppError(409, "PROCUREMENT_GEOMETRY_INVALID", "Предложение не прошло независимую проверку геометрии.")
    sheets = []
    for sid, f in formats.items():
        placements = [a for a in assignments if a.remnant_id == sid]
        sheets.append(ProposedSheet(sheet_id=sid, format=f, part_ids=[a.part_id for a in placements],
            placements=[Placement(part_id=a.part_id, remnant_id=sid, x_mm=a.x_mm, y_mm=a.y_mm, rot=a.rot) for a in placements],
            proposed_remaining_area_mm2=stock[sid].area-sum(parts[a.part_id].area for a in placements)))
    price_known = all(f.price_per_sheet_tg is not None for f in formats.values())
    total = sum((Decimal(f.price_per_sheet_tg) for f in formats.values()), Decimal(0)) if price_known else None
    warnings = ["Предложение NEW не является заказом поставщику или наличием на складе.",
        "Эвристическая геометрическая раскладка по правилам 5 мм / 3 мм; минимум листов и программа производства не доказаны.",
        "Остаток площади — плановый неразобранный остаток, не доступный дочерний кусок и не измеренный отход.",
        "Цена листа из подтверждённого справочника; наличие, доставка и сроки не подтверждены."]
    if unresolved:
        warnings.append("Часть деталей требует формата либо отдельного подтверждённого готового изделия; итог закупки неизвестен.")
    if not price_known:
        warnings.append("Закупочные цены части форматов неизвестны; оценка материала их не заменяет.")
    value = ProcurementPlan(**body.model_dump(), procurement_id=uid(), version=0, created_at=now(),
        catalog_snapshot=current, source_hashes=owner.source_hashes, sheets=sheets,
        unresolved_part_ids=sorted(unresolved), total_sheet_price_tg=format(total, "f") if total is not None and not unresolved else None,
        status="needs_data" if unresolved or not price_known else "proposed",
        validation_ref=canonical_hash({"parts": [vars_part(parts[pid]) for pid in sorted(covered)],
            "placements": [p.model_dump(mode="json") for s in sheets for p in s.placements]}),
        input_hash=canonical_hash({"request": body.model_dump(), "catalog": current.model_dump(mode="json"),
                                  "source_hashes": owner.source_hashes}), warnings=warnings)
    data = value.model_dump(mode="json")
    return data


def save_proposal(session, body, data, correlation):
    workspace(session, body.dataset_id)
    current = CuttingService(session).new_requirements(body.dataset_id, body.plan_id, body.revision)
    if (current.inventory_version != body.inventory_version
            or catalog(session, body.dataset_id).version != body.catalog_version):
        raise AppError(409, "PROCUREMENT_INPUTS_CHANGED", "Склад или форматы изменились во время расчёта.")
    session.add(ObjectRow(dataset_id=body.dataset_id, kind="procurement_plan", id=data["procurement_id"], version=0, data=data))
    audit(session, body.dataset_id, "procurement.proposed", data["procurement_id"], correlation, plan=data)
    return data


def vars_part(p):
    return dict(part_id=p.part_id, material_id=p.material_id, length_mm=p.length_mm,
                width_mm=p.width_mm, premium=p.premium)


def load(session, dataset_id, procurement_id):
    return ProcurementPlan.model_validate(get_object(session, dataset_id, "procurement_plan", procurement_id).data)


def receive(session, procurement_id, body, correlation):
    workspace(session, body.dataset_id)
    # Receipt reference identifies one physical delivery, independent of HTTP keys.
    old = session.get(ObjectRow, (body.dataset_id, "procurement_receipt", body.receipt_ref))
    intent = body.model_dump(exclude={"expected_version"}, mode="json") | {"procurement_id": procurement_id}
    if old:
        if old.data["intent_hash"] != canonical_hash(intent):
            raise AppError(409, "RECEIPT_REF_REUSED", "Документ поступления уже использован для других листов.")
        return old.data
    row = get_object(session, body.dataset_id, "procurement_plan", procurement_id, body.expected_version)
    proposal = ProcurementPlan.model_validate(row.data)
    sheets = {s.sheet_id: s for s in proposal.sheets}
    if not set(body.sheet_ids) <= set(sheets) or set(body.sheet_ids) & set(proposal.received_sheet_ids):
        raise AppError(409, "SHEET_ALREADY_RECEIVED", "Неизвестный лист или его поступление уже подтверждено.")
    # Catalogue revisions after preview require another reviewed proposal.
    if catalog(session, body.dataset_id).version != proposal.catalog_version:
        raise AppError(409, "CATALOG_VERSION_CONFLICT", "Справочник изменился; подтвердите новую закупочную потребность.")
    service, created, warnings = CuttingService(session), [], []
    inspected = {r.sheet_id: r for r in body.inspections}
    for sid in body.sheet_ids:
        f = sheets[sid].format
        actual = inspected[sid]
        if actual.material_id != f.material_id:
            raise AppError(409, "RECEIVED_MATERIAL_MISMATCH", "Материал отличается от выбранного формата; оформите отдельное поступление.")
        if actual.dimensions != f.dimensions:
            warnings.append(f"Размеры листа {sid} отличаются от предложения: для его использования нужен новый раскрой.")
        remnant = service.add_remnant(NewRemnant(dataset_id=body.dataset_id, material_id=f.material_id,
            dimensions=Dimensions(**actual.dimensions.model_dump()), defect=actual.defect, location_raw=body.location_raw))
        created.append(remnant.model_dump(mode="json"))
    proposal.received_sheet_ids = sorted(set(proposal.received_sheet_ids) | set(body.sheet_ids))
    proposal.version += 1
    proposal.status = "received" if len(proposal.received_sheet_ids) == len(sheets) else "partially_received"
    row.version, row.data = proposal.version, proposal.model_dump(mode="json")
    result = dict(dataset_id=body.dataset_id, procurement_id=procurement_id, receipt_ref=body.receipt_ref,
        operator=body.operator, note=body.note, received_at=now(), remnants=created,
        inspection_confirmed=True, warnings=warnings,
        intent_hash=canonical_hash(intent), proposal_version=proposal.version)
    session.add(ObjectRow(dataset_id=body.dataset_id, kind="procurement_receipt", id=body.receipt_ref, version=0, data=result))
    audit(session, body.dataset_id, "procurement.received", procurement_id, correlation, receipt=result)
    return result
