"""Changes invalidate dependants; reserved unavailable pieces are held, never silently freed."""

from sqlalchemy import select

from glassflow.contracts.baskets import Basket
from glassflow.contracts.cutting import ImpactRequest, MeasurementUpdate, RemnantUpdate, WithdrawRequest
from glassflow.contracts.orders import OrderSheet
from glassflow.contracts.recovery import RecoveryDependency, RecoveryEvent
from glassflow.core.domain_sources import domain_error
from glassflow.core.errors import AppError
from glassflow.core.models import ObjectRow, now, uid
from glassflow.core.uow import audit, get_object
from glassflow.modules.crm.service import refresh_reminder
from glassflow.modules.cutting.service import CuttingError, CuttingService
from glassflow.modules.platform import baskets, orders
from glassflow.modules.platform.imports import dataset
from glassflow.modules.platform.kb import kb_head


def inventory(service, dataset_id):
    return service.inventory_token(dataset_id)


def dependencies(session, dataset_id, services, correlation, remnant_id=None):
    result = []
    for row in session.scalars(select(ObjectRow).where(ObjectRow.dataset_id == dataset_id,
            ObjectRow.kind.in_(["order_sheet", "basket", "reminder"]))):
        previous = row.version
        before = dict(row.data)
        if row.kind == "order_sheet":
            value = OrderSheet.model_validate(before)
            references = {value.facts.remnant.remnant_id} if value.facts else set()
            if remnant_id is not None and remnant_id not in references:
                continue
            immutable = value.lifecycle in {"handed_over", "completed", "cancelled"}
            state_before = value.lifecycle if immutable else value.quote_state
            current = orders.recheck(session, value, services, correlation)
            state_after = current.lifecycle if immutable else current.quote_state
            needed = "Завершённое действие сохранено; история не переписывается." if immutable else (
                "Пересчитать и явно привязать новые факты." if state_after == "stale" else "Проверено, действие не требуется.")
        elif row.kind == "basket":
            value = Basket.model_validate(before)
            references = set(value.facts.stock.remnant_versions) if value.facts and value.facts.stock else set()
            if remnant_id is not None and remnant_id not in references:
                continue
            immutable = value.state in {"handed_over", "completed", "cancelled"}
            state_before = value.state
            state_after = baskets.recheck(session, value, services, correlation).state
            needed = "Переданное/завершённое сохранено; новый расчёт не заменяет исполнение." if immutable else (
                "Повторно подобрать всю корзину и подтвердить изменения." if state_after == "stale" else "Проверено, действие не требуется.")
        else:
            if remnant_id is not None and before.get("subject_ref") != remnant_id:
                continue
            immutable = before["state"] in {"done", "cancelled"}
            state_before = before["state"]
            refresh_reminder(session, row, services, correlation)
            state_after = row.data["state"]
            needed = "Создать актуальную задачу после перепроверки предмета." if state_after == "stale" else "Проверено; сообщение не отправлялось."
        result.append(RecoveryDependency(subject_type=row.kind, subject_id=row.id, previous_version=previous,
            current_version=row.version, state_before=state_before, state_after=state_after,
            immutable=immutable, action_needed=needed))
    return result


def create(session, body, services, correlation):
    if dataset(session, body.dataset_id).mode != "workspace":
        raise AppError(409, "WORKSPACE_REQUIRED", "Восстановление выполняется в рабочей копии.")
    service = CuttingService(session, actor=body.operator, correlation_id=correlation)
    before = inventory(service, body.dataset_id)
    event_id, applied, held, impact, interval_impact = uid(), False, False, None, None
    if body.event_kind != "recheck":
        piece = service.get_remnant(body.dataset_id, body.remnant_id)
        if piece.version != body.expected_remnant_version:
            raise AppError(409, "VERSION_CONFLICT", "Остаток изменился; обновите данные.")
        existing_hold = session.get(ObjectRow, (body.dataset_id, "recovery_hold", body.remnant_id))
        if existing_hold and existing_hold.data.get("active"):
            raise AppError(409, "RECOVERY_HOLD_ACTIVE", "Сначала завершите проверку уже зарегистрированного изменения.")
        if piece.status == "consumed":
            raise AppError(409, "REMNANT_CONSUMED", "Завершённый физический расход не переписывается.")
        if body.event_kind == "measurement":
            _, actual = domain_error(lambda: service.update_measurement(body.remnant_id, MeasurementUpdate(
                dataset_id=body.dataset_id, expected_version=piece.version, dimensions=body.dimensions, reason=body.note)))
            impact, applied = actual.model_dump(mode="json"), True
            if body.measurement_interval:
                interval_impact = domain_error(lambda: service.impact(ImpactRequest(dataset_id=body.dataset_id,
                    remnant_id=body.remnant_id, change="measurement", dimensions=body.measurement_interval.low))).model_dump(mode="json")
        else:
            try:
                if body.event_kind == "defect":
                    service.update_remnant(body.remnant_id, RemnantUpdate(dataset_id=body.dataset_id,
                        expected_version=piece.version, defect=True, reason=body.note))
                else:
                    service.withdraw(body.remnant_id, WithdrawRequest(dataset_id=body.dataset_id,
                        expected_version=piece.version, reason=body.note))
                applied = True
            except CuttingError as exc:
                if exc.code not in {"RESERVED_LAYOUT_AFFECTED", "REMNANT_RESERVED"}:
                    raise AppError(exc.status, exc.code, exc.message_ru, conflicts=exc.conflict_objects) from None
                held = True
                hold = existing_hold or ObjectRow(dataset_id=body.dataset_id, kind="recovery_hold",
                    id=body.remnant_id, version=0, data={})
                hold.version += 1
                hold.data = dict(active=True, event_id=event_id, reason=body.note, operator=body.operator,
                                 event_kind=body.event_kind, expected_remnant_version=piece.version)
                session.add(hold)
                session.flush()
    linked = dependencies(session, body.dataset_id, services, correlation, body.remnant_id)
    value = RecoveryEvent(**body.model_dump(), event_id=event_id, version=0, created_at=now(),
        status="needs_human" if held else "assessed", domain_change_applied=applied, hold_active=held,
        before_inventory_version=before, after_inventory_version=inventory(service, body.dataset_id),
        kb_version=kb_head(session, body.dataset_id)["kb_version"], dependencies=linked,
        impact=impact, interval_impact=interval_impact, notes=[
            "Пересчёт не меняет уже выполненное и не снимает чужие резервы.",
            "Интервальное воздействие само по себе не является найденным устойчивым планом."] + ([
                "Кусок на проверке. Владелец должен явно освободить резерв перед применением изменения."] if held else []))
    data = value.model_dump(mode="json")
    session.add(ObjectRow(dataset_id=body.dataset_id, kind="recovery_event", id=event_id, version=0, data=data))
    audit(session, body.dataset_id, "recovery.assessed", event_id, correlation, event=data)
    return data


def load(session, dataset_id, event_id, version=None):
    return RecoveryEvent.model_validate(get_object(session, dataset_id, "recovery_event", event_id, version).data)


def resolve_hold(session, event_id, body, services, correlation):
    event = load(session, body.dataset_id, event_id, body.expected_version)
    hold = get_object(session, body.dataset_id, "recovery_hold", event.remnant_id)
    if not hold.data.get("active") or hold.data.get("event_id") != event_id:
        raise AppError(409, "RECOVERY_HOLD_CHANGED", "Проверка куска уже завершена или относится к другому событию.")
    service = CuttingService(session, actor=body.operator, correlation_id=correlation)
    if event.event_kind == "defect":
        domain_error(lambda: service.update_remnant(event.remnant_id, RemnantUpdate(dataset_id=body.dataset_id,
            expected_version=body.expected_remnant_version, defect=True, reason=body.note)))
    else:
        domain_error(lambda: service.withdraw(event.remnant_id, WithdrawRequest(dataset_id=body.dataset_id,
            expected_version=body.expected_remnant_version, reason=body.note)))
    hold.version += 1
    hold.data = {**hold.data, "active": False, "resolved_at": now(), "resolved_by": body.operator}
    event.version += 1
    event.hold_active, event.domain_change_applied, event.status = False, True, "assessed"
    event.after_inventory_version = inventory(service, body.dataset_id)
    event.dependencies = dependencies(session, body.dataset_id, services, correlation, event.remnant_id)
    row = get_object(session, body.dataset_id, "recovery_event", event_id)
    row.version, row.data = event.version, event.model_dump(mode="json")
    audit(session, body.dataset_id, "recovery.hold_resolved", event_id, correlation, event=row.data)
    return row.data
