"""Changes invalidate dependants; reserved unavailable pieces are held, never silently freed."""

from sqlalchemy import select

from glassflow.contracts.baskets import Basket
from glassflow.contracts.cutting import (
    ImpactRequest,
    MeasurementUpdate,
    RemnantUpdate,
    ScenarioConfirmRequest,
    WithdrawRequest,
)
from glassflow.contracts.orders import OrderSheet
from glassflow.contracts.recovery import RecoveryDependency, RecoveryEvent
from glassflow.core.domain_sources import domain_error
from glassflow.core.errors import AppError
from glassflow.core.jobs import enqueue, get_job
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
    physical_reconciliation = False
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
            try:
                _, actual = domain_error(lambda: service.update_measurement(body.remnant_id, MeasurementUpdate(
                    dataset_id=body.dataset_id, expected_version=piece.version, dimensions=body.dimensions, reason=body.note)))
                impact, applied = actual.model_dump(mode="json"), True
            except AppError as exc:
                if exc.code != "PHYSICAL_EXECUTION_STARTED":
                    raise
                held, physical_reconciliation = True, True
            if body.measurement_interval and not held:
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
        if held:
            physical_reconciliation = physical_reconciliation or bool(service._production_progress(
                service._remnant_row(body.dataset_id, body.remnant_id)))
            hold = existing_hold or ObjectRow(dataset_id=body.dataset_id, kind="recovery_hold",
                id=body.remnant_id, version=0, data={})
            hold.version += 1
            hold.data = dict(active=True, event_id=event_id, reason=body.note, operator=body.operator,
                event_kind=body.event_kind, expected_remnant_version=piece.version,
                observed_dimensions=body.dimensions.model_dump() if body.dimensions else None,
                physical_reconciliation_required=physical_reconciliation)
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
                ("Наблюдение после начала резов сохранено. Геометрия и выполненные операции не переписаны; нужна сверка фактических частей."
                 if physical_reconciliation else
                 "Кусок на проверке. Владелец должен явно освободить резерв перед применением изменения.")] if held else []),
        physical_reconciliation_required=physical_reconciliation)
    data = value.model_dump(mode="json")
    session.add(ObjectRow(dataset_id=body.dataset_id, kind="recovery_event", id=event_id, version=0, data=data))
    audit(session, body.dataset_id, "recovery.assessed", event_id, correlation, event=data)
    return data


def load(session, dataset_id, event_id, version=None):
    return RecoveryEvent.model_validate(get_object(session, dataset_id, "recovery_event", event_id, version).data)


def resolve_hold(session, event_id, body, services, correlation):
    event = load(session, body.dataset_id, event_id, body.expected_version)
    if event.physical_reconciliation_required:
        raise AppError(409, "PARTIAL_MEASUREMENT_REQUIRES_INSPECTION",
            "Исполнение уже начато. Сверьте фактические части; ошибочное наблюдение можно отозвать только после подтверждения сохранённой геометрии.")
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


def inspect_and_retract(session, event_id, body, correlation):
    """A false observation can be retracted; true changed geometry is never overwritten."""
    from glassflow.contracts.cutting import Placement, ProductionProgram
    from glassflow.modules.cutting.conversion import to_assignment
    from glassflow.modules.cutting.domain import PartSpec
    from glassflow.modules.cutting.production import replay_program

    event = load(session, body.dataset_id, event_id, body.expected_version)
    hold = get_object(session, body.dataset_id, "recovery_hold", event.remnant_id)
    if not event.physical_reconciliation_required or not hold.data.get("active") or hold.data.get("event_id") != event_id:
        raise AppError(409, "RECOVERY_HOLD_CHANGED", "Нужна активная проверка начатого физического исполнения.")
    service = CuttingService(session)
    piece = service.get_remnant(body.dataset_id, event.remnant_id)
    if piece.version != body.expected_remnant_version:
        raise AppError(409, "VERSION_CONFLICT", "Кусок изменился; повторите сверку.")
    if (body.confirmed_dimensions != piece.dimensions or body.confirmed_defect != piece.defect
            or not body.note.strip()):
        raise AppError(409, "INSPECTION_GEOMETRY_CHANGED",
            "Факты отличаются от истории начатого исполнения. Блокировка сохраняется до сверки оставшихся участков; автоматическая подмена геометрии запрещена.")
    source = service.load_snapshot(body.dataset_id)
    progress = service._production_progress(service._remnant_row(body.dataset_id, event.remnant_id))
    if not progress:
        raise AppError(409, "PHYSICAL_PROGRESS_CHANGED", "Не найдено начатое исполнение для сверки.")
    for row in progress:
        execution = get_object(session, body.dataset_id, "cut_execution", row.data["execution_ref"]).data
        parts = {p["part_id"]: PartSpec(p["part_id"], p["order_id"], p["material_id"],
            p["dimensions"]["length_mm"], p["dimensions"]["width_mm"], p["premium"]) for p in execution["parts"]}
        placements = [to_assignment(Placement.model_validate(p)) for p in execution["actual_plan"]["placements"]]
        program = next((p for p in execution.get("production_programs", []) if p["remnant_id"] == event.remnant_id), None)
        if program is None:
            raise AppError(409, "PROGRAM_REQUIRED", "Сохранённая программа не найдена; блокировка остаётся.")
        try:
            replay_program(ProductionProgram.model_validate(program), source.remnants[event.remnant_id], parts,
                           placements, tempered=source.is_tempered(piece.material_id))
        except ValueError:
            raise AppError(409, "INSPECTION_PROGRAM_MISMATCH", "Сохранённая программа больше не соответствует фактам; блокировка остаётся.") from None
    hold.version += 1
    hold.data = {**hold.data, "active": False, "resolved_at": now(), "resolved_by": body.operator,
                 "observation_retracted": True, "inspection_note": body.note}
    event.hold_active, event.observation_retracted, event.physical_reconciliation_required = False, True, False
    event.status = "resolved"
    event.after_inventory_version = inventory(service, body.dataset_id)
    event.notes.append("Наблюдение отозвано после повторной ручной сверки. Сохранённая геометрия и программа подтверждены; выполненные резы не отменялись.")
    return save_event(session, event, "observation_retracted_after_inspection", correlation)


def save_event(session, event, action, correlation):
    row = get_object(session, event.dataset_id, "recovery_event", event.event_id)
    event.version += 1
    row.version, row.data = event.version, event.model_dump(mode="json")
    audit(session, event.dataset_id, f"recovery.{action}", event.event_id, correlation, event=row.data)
    return row.data


def repair(session, event_id, body, services, correlation):
    from glassflow.contracts.cutting import MeasurementInterval as CuttingInterval
    from glassflow.modules.cutting.scenarios import prepare_scenario_job

    event = load(session, body.dataset_id, event_id, body.expected_version)
    if event.hold_active or event.status == "resolved" or event.selected_candidate_id:
        raise AppError(409, "RECOVERY_NOT_READY", "Сначала разрешите проверку куска; применённое решение не повторяется.")
    if event.repair_job_id and get_job(session, event.repair_job_id, body.dataset_id).state in {"queued", "running"}:
        raise AppError(409, "RECOVERY_ALREADY_RUNNING", "Расчёт уже выполняется; дождитесь результата или отмените его.")
    if "cutting.scenarios" not in services.job_handlers:
        raise AppError(503, "SCENARIO_WORKER_UNAVAILABLE", "Общий обработчик альтернатив не подключён.")
    request = body.scenario.model_copy(deep=True)
    if request.dataset_id != body.dataset_id:
        raise AppError(409, "RECOVERY_DATASET_MISMATCH", "Решение должно относиться к тому же набору.")
    if request.profile == "operator_interval_lower" and event.measurement_interval:
        interval = event.measurement_interval
        supplied = {r.remnant_id: r for r in request.measurement_intervals}
        supplied[event.remnant_id] = CuttingInterval(remnant_id=event.remnant_id, low=interval.low,
            nominal=event.dimensions, high=interval.high, operator=event.operator, note=interval.operator_basis)
        request.measurement_intervals = list(supplied.values())
    payload = domain_error(lambda: prepare_scenario_job(session, request))
    # Recover the affected portfolio/selection, not an unrelated convenient plan.
    if event.remnant_id and payload.get("baseline") and event.impact and event.impact.get("affected_part_ids"):
        baseline_parts = {p["part_id"] for p in payload["baseline"]["placements"]}
        if not set(event.impact["affected_part_ids"]) <= baseline_parts:
            raise AppError(409, "RECOVERY_SCOPE_MISMATCH", "Решение не покрывает затронутые детали.")
    job = enqueue(session, body.dataset_id, "cutting.scenarios", payload)
    session.flush()
    event.repair_job_id, event.scenario_id, event.status = job.id, None, "repairing"
    event.notes.append("Новый расчёт использует актуальный снимок; изменение плана потребует отдельного подтверждения.")
    return save_event(session, event, "repair_started", correlation)


def refresh(session, dataset_id, event_id, correlation):
    from glassflow.modules.cutting.scenarios import get_scenario

    event = load(session, dataset_id, event_id)
    if event.status != "repairing" or not event.repair_job_id:
        return event
    job = get_job(session, event.repair_job_id, dataset_id)
    if job.state in {"queued", "running"}:
        return event
    result = (job.result or {}).get("scenario", {})
    if job.state == "completed" and result.get("scenario_id"):
        event.scenario_id = result["scenario_id"]
        scenario = get_scenario(session, dataset_id, event.scenario_id)
        event.status = "proposed" if scenario.state == "ready" else "needs_human"
        if scenario.state != "ready":
            event.notes.append("Исходные факты изменились во время расчёта; нужен новый пересчёт.")
    else:
        event.status = "needs_human"
        event.notes.append(f"Расчёт остановлен ({job.state}); прежние обязательства сохранены. Повтор выполняется явно.")
    save_event(session, event, "repair_finished", correlation)
    return event


def confirm(session, event_id, body, services, correlation):
    from glassflow.modules.cutting.scenarios import confirm_scenario

    event = load(session, body.dataset_id, event_id)
    if event.scenario_id != body.scenario_id or event.hold_active:
        raise AppError(409, "RECOVERY_SCENARIO_CHANGED", "Выберите актуальное решение этого события после проверки куска.")
    if event.selected_candidate_id:
        if event.selected_candidate_id == body.candidate_id:
            return event.model_dump(mode="json")  # Semantic retry, even with a new HTTP key/version.
        raise AppError(409, "RECOVERY_ALREADY_APPLIED", "Другое решение не заменяет уже применённое молча.")
    if event.version != body.expected_version or event.status != "proposed":
        raise AppError(409, "VERSION_CONFLICT", "Событие изменилось; обновите результат восстановления.")
    domain_error(lambda: confirm_scenario(session, body.scenario_id, ScenarioConfirmRequest(
        dataset_id=body.dataset_id, expected_version=body.scenario_version, candidate_id=body.candidate_id,
        expected_remnant_versions=body.expected_remnant_versions, owner_context=body.owner_context)))
    event.selected_candidate_id = body.candidate_id
    event.dependencies = dependencies(session, body.dataset_id, services, correlation, event.remnant_id)
    event.status = "needs_human" if any(d.state_after == "stale" for d in event.dependencies) else "resolved"
    event.after_inventory_version = inventory(CuttingService(session), body.dataset_id)
    event.notes.append("План применён canonical-командой; устаревшие предложения и документы требуют явной повторной привязки.")
    return save_event(session, event, "confirmed", correlation)
