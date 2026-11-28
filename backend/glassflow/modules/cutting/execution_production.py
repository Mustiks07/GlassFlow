"""Operator production attachments and irreversible progress over existing C2 executions."""

from typing import Annotated, Literal

from fastapi import APIRouter, Header, Query, Request
from sqlalchemy import select

from glassflow.contracts.cutting import (
    CutPlan,
    ExecutionDetail,
    ExecutionProductionAttach,
    ExecutionProductionHistory,
    ExecutionProgress,
    ExecutionProgressRequest,
    ExecutionSummary,
    OutputIdentityCommand,
    OutputIdentityEvidence,
    Part,
    PlanProductionProgramRequest,
    PlanProductionReplayRequest,
    ProductionAttachmentEvidence,
    ProductionProgram,
    ProductionProgramEvidence,
    ProductionProgramRequest,
    ProductionReplayEvidence,
    ProductionReplayRequest,
)
from glassflow.contracts.material_use import MaterialUseScope
from glassflow.core.errors import AppError
from glassflow.core.models import AuditRow, MaterialUseRow, ObjectRow, now, uid
from glassflow.core.uow import audit, canonical_hash, get_object, idempotent, write_transaction

from .conversion import to_assignment
from .domain import PartSpec
from .output_identities import check_output_names, reserve_output_identities, resolved_output_data
from .outputs import physically_used_remnants, recorded_rectangles, validate_outputs
from .production import build_program, production_alternative, replay_program
from .service import CuttingError, CuttingService

router = APIRouter(tags=["production"])


def execution_geometry(session, data):
    from .workflows import ensure_execution_continuation, physical_snapshot

    scope = MaterialUseScope.model_validate(data["scope"])
    ensure_execution_continuation(session, scope, data["execution_ref"])
    parts = {p.part_id: PartSpec(p.part_id, scope.subject_id, p.material_id,
        p.dimensions.length_mm, p.dimensions.width_mm, p.premium) for p in [Part.model_validate(p) for p in data["parts"]]}
    snapshot = physical_snapshot(session, scope, parts)
    placements = [to_assignment(p) for p in CutPlan.model_validate(data["actual_plan"]).placements]
    return snapshot, placements


def validate_execution_production(session, data, *, final=False):
    data = resolved_output_data(session, data)
    check_output_names(session, data)
    snapshot, placements = execution_geometry(session, data)
    service = CuttingService(session)
    programs = {p.remnant_id: p for p in [ProductionProgram.model_validate(p) for p in data.get("production_programs", [])]}
    if len(programs) != len(data.get("production_programs", [])):
        raise AppError(422, "DUPLICATE_PROGRAM", "Повтор программы одного физического куска.")
    replayed = {}
    for rid, program in programs.items():
        if rid not in snapshot.remnants or program.dataset_id != snapshot.dataset_id:
            raise AppError(409, "PROGRAM_SCOPE_CHANGED", "Программа относится к другому куску или набору.")
        try:
            replayed[rid] = replay_program(program, snapshot.remnants[rid], snapshot.parts, placements,
                                           tempered=snapshot.is_tempered(snapshot.remnants[rid].material_id))
        except ValueError as exc:
            raise AppError(422, "PROGRAM_INVALID", str(exc)) from exc
    seen = set()
    balances = {}
    physically_used = physically_used_remnants(service, data)
    for group in data.get("output_sets", []):
        from glassflow.contracts.cutting import ExecutionParentOutputs
        output = ExecutionParentOutputs.model_validate(group)
        rid = output.remnant_id
        if rid in seen or rid not in snapshot.remnants:
            raise AppError(422, "OUTPUT_PARENT_INVALID", "Повтор или посторонний родитель выходов.")
        seen.add(rid)
        if rid not in physically_used and output.children:
            raise AppError(422, "UNUSED_PARENT_OUTPUTS", "Нетронутый возвращаемый кусок не может одновременно создавать дочерний материал.")
        parent = service._remnant_row(snapshot.dataset_id, rid)
        if snapshot.is_tempered(parent.material_id) and output.children:
            raise AppError(422, "TEMPERED_CHILDREN_FORBIDDEN", "Закалённый кусок не режется.")
        if any(c.x_mm is None or c.y_mm is None for c in output.children):
            raise AppError(422, "OUTPUT_COORDINATES_REQUIRED", "Для фактических выходов нужны координаты каждого ребёнка.")
        rectangles = recorded_rectangles(service, parent, data)
        balances[rid] = validate_outputs(parent.length_mm, parent.width_mm, output.children, rectangles)
        kerf = replayed.get(rid, {}).get("modelled_kerf_area_mm2", 0)
        if kerf > balances[rid]["unclassified_remainder_mm2"]:
            raise AppError(422, "MATERIAL_BALANCE_EXCEEDED", "Потери программы превышают остаток физического баланса.")
        balances[rid]["modelled_kerf_area_mm2"] = kerf
        balances[rid]["unclassified_scrap_area_mm2"] = balances[rid]["unclassified_remainder_mm2"] - kerf
        if rid in replayed:
            offcuts = list(replayed[rid]["offcuts"].values())
            for child in output.children:
                geometry = {"x_mm": child.x_mm, "y_mm": child.y_mm,
                    "length_mm": child.dimensions.length_mm, "width_mm": child.dimensions.width_mm}
                if geometry not in offcuts:
                    raise AppError(422, "OUTPUT_NOT_PROGRAM_LEAF", "Фактический остаток должен быть целым проверенным выходом программы.")
    progress = session.get(ObjectRow, (snapshot.dataset_id, "cut_execution_progress", data["execution_ref"]))
    if progress and progress.data.get("execution_version") != data["execution_version"]:
        raise AppError(409, "PROGRESS_EXECUTION_CHANGED", "Программа уже начатого исполнения изменилась.")
    if final and progress and not progress.data.get("complete"):
        raise AppError(409, "PHYSICAL_EXECUTION_INCOMPLETE", "Сначала подтвердите завершение всех начатых резов.")
    return {"sequence_verified": bool(programs) and set(programs) == set(snapshot.remnants), "programs": replayed, "balances": balances,
            "physical_execution_confirmed": False}


@router.post("/cutting/cut-program", response_model=ProductionProgramEvidence)
def propose_program(body: ProductionProgramRequest, request: Request):
    with request.app.state.session_factory() as session:
        row = get_object(session, body.dataset_id, "cut_execution", body.execution_ref, body.execution_version)
        progress = session.get(ObjectRow, (body.dataset_id, "cut_execution_progress", body.execution_ref))
        if progress and any(progress.data.get("completed_operations", {}).values()):
            raise AppError(409, "PHYSICAL_EXECUTION_STARTED", "После начала резов используйте сохранённую программу, не новое предложение.")
        snapshot, placements = execution_geometry(session, row.data)
        if body.remnant_id not in snapshot.remnants:
            raise AppError(409, "PROGRAM_PARENT_MISMATCH", "Кусок не входит в фактическое исполнение.")
    parent = snapshot.remnants[body.remnant_id]
    program = build_program(body.dataset_id, parent, snapshot.parts, placements, body.profile,
                            tempered=snapshot.is_tempered(parent.material_id))
    replay = None if program.status != "certified_sequence" else replay_program(program, parent,
        snapshot.parts, placements, tempered=snapshot.is_tempered(parent.material_id))
    alternative = None if program.status == "certified_sequence" else production_alternative(
        snapshot, placements, body.remnant_id, body.profile)
    return {"program": program, "replay": replay, "physical_execution_confirmed": False, "alternative": alternative}


@router.post("/cutting/cut-program/verify", response_model=ProductionReplayEvidence)
def verify_program(body: ProductionReplayRequest, request: Request):
    if (body.program.dataset_id != body.dataset_id or body.program.profile != body.profile
            or body.program.remnant_id != body.remnant_id):
        raise AppError(422, "PROGRAM_SCOPE_CHANGED", "Набор, кусок или профиль программы изменён.")
    with request.app.state.session_factory() as session:
        row = get_object(session, body.dataset_id, "cut_execution", body.execution_ref, body.execution_version)
        snapshot, placements = execution_geometry(session, row.data)
    try:
        return replay_program(body.program, snapshot.remnants[body.remnant_id], snapshot.parts, placements,
                              tempered=snapshot.is_tempered(snapshot.remnants[body.remnant_id].material_id))
    except (ValueError, KeyError) as exc:
        raise AppError(422, "PROGRAM_INVALID", str(exc)) from exc


def capture_plan_geometry(session, dataset_id, plan_id, revision, remnant_id):
    service = CuttingService(session)
    row = service._plan_row(dataset_id, plan_id, revision)
    snapshot, placements = service.load_snapshot(dataset_id), service._assignments(row)
    report = service._validate(dataset_id, row, placements, snapshot)
    if not report.valid:
        raise AppError(409, "PLAN_GEOMETRY_STALE", "Исходный план недопустим на текущем складе; сначала восстановите его.")
    if remnant_id not in {a.remnant_id for a in placements if a.remnant_id != "NEW"}:
        raise AppError(422, "PROGRAM_PARENT_MISMATCH", "Выберите используемый физический кусок этого плана.")
    parent = service._remnant_row(dataset_id, remnant_id)
    if any(p.data.get("completed_operations", {}).get(remnant_id, 0) > 0 for p in service._production_progress(parent)):
        raise AppError(409, "PHYSICAL_EXECUTION_STARTED", "Начатые резы доступны в истории исполнения, а не в новом предложении.")
    return service._validation_snapshot(snapshot), placements, row.revision


@router.post("/plans/{plan_id}/cut-program", response_model=ProductionProgramEvidence)
def propose_plan_program(plan_id: str, body: PlanProductionProgramRequest, request: Request):
    with request.app.state.session_factory() as session:
        snapshot, placements, revision = capture_plan_geometry(session, body.dataset_id, plan_id,
                                                              body.plan_revision, body.remnant_id)
    parent = snapshot.remnants[body.remnant_id]
    program = build_program(body.dataset_id, parent, snapshot.parts, placements, body.profile,
                            tempered=snapshot.is_tempered(parent.material_id))
    replay = None if program.status != "certified_sequence" else replay_program(program, parent,
        snapshot.parts, placements, tempered=snapshot.is_tempered(parent.material_id))
    alternative = None if replay else production_alternative(snapshot, placements, body.remnant_id, body.profile)
    return {"program": program, "replay": replay, "alternative": alternative,
            "source_plan": {"plan_id": plan_id, "revision": revision}, "physical_execution_confirmed": False}


@router.post("/plans/{plan_id}/cut-program/verify", response_model=ProductionReplayEvidence)
def verify_plan_program(plan_id: str, body: PlanProductionReplayRequest, request: Request):
    if (body.program.dataset_id != body.dataset_id or body.program.profile != body.profile
            or body.program.remnant_id != body.remnant_id):
        raise AppError(422, "PROGRAM_SCOPE_CHANGED", "Набор, кусок или профиль программы изменён.")
    with request.app.state.session_factory() as session:
        snapshot, placements, _ = capture_plan_geometry(session, body.dataset_id, plan_id,
                                                       body.plan_revision, body.remnant_id)
    try:
        return replay_program(body.program, snapshot.remnants[body.remnant_id], snapshot.parts, placements,
                              tempered=snapshot.is_tempered(snapshot.remnants[body.remnant_id].material_id))
    except ValueError as exc:
        raise AppError(422, "PROGRAM_INVALID", str(exc)) from exc


@router.post("/cutting/executions/{execution_ref}/production", response_model=ProductionAttachmentEvidence)
def attach_production(execution_ref: str, body: ExecutionProductionAttach, request: Request,
                      idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        def action():
            row = get_object(session, body.dataset_id, "cut_execution", execution_ref, body.expected_version)
            if session.scalar(select(MaterialUseRow.id).where(MaterialUseRow.dataset_id == body.dataset_id,
                    MaterialUseRow.execution_ref == execution_ref)) or session.get(ObjectRow,
                    (body.dataset_id, "cut_execution_progress", execution_ref)):
                raise AppError(409, "EXECUTION_IMMUTABLE", "Начатую или учтённую физическую историю нельзя переписать.")
            if row.data.get("production_recorded") or session.get(ObjectRow,
                    (body.dataset_id, "cut_execution_production", execution_ref)):
                raise AppError(409, "PRODUCTION_ALREADY_RECORDED", "Производственные факты уже сохранены; история не перезаписывается.")
            service = CuttingService(session)
            if any(service._production_progress(service._remnant_row(body.dataset_id, rid))
                   for rid in row.data["scope"]["remnant_versions"]):
                raise AppError(409, "PHYSICAL_EXECUTION_STARTED", "По этому материалу уже начато другое физическое исполнение.")
            derived_ref = uid()
            value = {**row.data, "production_programs": [p.model_dump(mode="json") for p in body.programs],
                "output_sets": [g.model_dump(mode="json") for g in body.output_sets], "production_recorded": True,
                "production_operator": body.operator, "production_note": body.note,
                "source_execution_ref": execution_ref, "execution_ref": derived_ref, "execution_version": 1}
            value["created_at"] = now()
            evidence = validate_execution_production(session, value)
            value, _ = reserve_output_identities(session, value, body.operator, body.note, expected_version=0)
            evidence = validate_execution_production(session, value)
            # cut_execution is immutable in SQLite. Append a derived evidence
            # artifact; never weaken that trigger to attach production data.
            session.add(ObjectRow(dataset_id=body.dataset_id, kind="cut_execution", id=derived_ref, version=1, data=value))
            session.add(ObjectRow(dataset_id=body.dataset_id, kind="cut_execution_production", id=execution_ref, version=1,
                                  data={"execution_ref": derived_ref, "execution_version": 1}))
            audit(session, body.dataset_id, "cut.production_recorded", derived_ref, request.state.correlation_id,
                  operator=body.operator, source_execution_ref=execution_ref, source_hash=canonical_hash(value))
            return {"execution_ref": derived_ref, "execution_version": 1, "evidence": evidence}
        return idempotent(session, body.dataset_id, f"cut.production:{execution_ref}", idempotency_key,
                          body.model_dump(mode="json"), action)


@router.post("/cutting/executions/{execution_ref}/progress", response_model=ExecutionProgress)
def record_progress(execution_ref: str, body: ExecutionProgressRequest, request: Request,
                    idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        def action():
            execution = get_object(session, body.dataset_id, "cut_execution", execution_ref)
            if not execution.data.get("production_recorded") or not execution.data.get("production_programs"):
                raise AppError(409, "PROGRAM_REQUIRED", "Сначала подтвердите производственные программы.")
            working, _ = reserve_output_identities(session, execution.data, body.operator, body.note)
            validate_execution_production(session, working)
            row = session.get(ObjectRow, (body.dataset_id, "cut_execution_progress", execution_ref))
            version = row.version if row else 0
            if body.expected_version != version:
                raise AppError(409, "VERSION_CONFLICT", "Физический прогресс уже изменён.")
            old = row.data.get("completed_operations", {}) if row else {}
            programs = {p["remnant_id"]: p for p in execution.data["production_programs"]}
            counts = {rid: old.get(rid, 0) for rid in programs}
            if set(body.completed_operations) - set(programs):
                raise AppError(422, "PROGRESS_PARENT_INVALID", "Прогресс относится к неизвестной программе.")
            counts.update(body.completed_operations)
            if any(not old.get(rid, 0) <= n <= len(programs[rid]["operations"]) for rid, n in counts.items()):
                raise AppError(409, "PHYSICAL_PROGRESS_IMMUTABLE", "Уже выполненные резы нельзя отменить или придумать.")
            value = {"execution_ref": execution_ref, "execution_version": execution.version,
                "parent_remnant_ids": list(execution.data["scope"]["remnant_versions"]),
                "completed_operations": counts, "complete": all(n == len(programs[rid]["operations"]) for rid, n in counts.items()),
                "operator": body.operator, "note": body.note}
            if row is None:
                row = ObjectRow(dataset_id=body.dataset_id, kind="cut_execution_progress", id=execution_ref, version=0, data={})
                session.add(row)
            row.version, row.data = version + 1, value
            audit(session, body.dataset_id, "cut.production_progress", execution_ref, request.state.correlation_id,
                  progress_version=row.version, operator=body.operator, completed_operations=counts)
            return {"version": row.version, **value}
        return idempotent(session, body.dataset_id, f"cut.progress:{execution_ref}", idempotency_key,
                          body.model_dump(mode="json"), action)


@router.get("/cutting/executions/{execution_ref}/production", response_model=ExecutionProductionHistory)
def production_history(execution_ref: str, dataset_id: str, request: Request):
    with request.app.state.session_factory() as session:
        row = get_object(session, dataset_id, "cut_execution", execution_ref)
        data = resolved_output_data(session, row.data)
        identities = session.get(ObjectRow, (dataset_id, "cut_output_identity_batch", execution_ref))
        progress = session.get(ObjectRow, (dataset_id, "cut_execution_progress", execution_ref))
        return {"execution_ref": execution_ref, "execution_version": row.version,
            "programs": data.get("production_programs", []), "output_sets": data.get("output_sets", []),
            "identity_version": identities.version if identities else 0,
            "progress": None if progress is None else {"version": progress.version, **progress.data},
            "operator_recorded": True, "sensor_verified": False}


def execution_summary(session, row):
    data = row.data
    scope = MaterialUseScope.model_validate(data["scope"])
    usage = session.scalar(select(MaterialUseRow).where(MaterialUseRow.dataset_id == row.dataset_id,
        MaterialUseRow.execution_ref == row.id))
    progress = session.get(ObjectRow, (row.dataset_id, "cut_execution_progress", row.id))
    derived = session.get(ObjectRow, (row.dataset_id, "cut_execution_production", row.id))
    identities = session.get(ObjectRow, (row.dataset_id, "cut_output_identity_batch", row.id))
    if usage is not None:
        state = "consumed"
    elif derived is not None:
        state = "source_history"
    else:
        state = "prepared" if data.get("production_recorded") else "recorded"
        if progress:
            state = "ready_for_confirmation" if progress.data.get("complete") else (
                "in_progress" if any(progress.data.get("completed_operations", {}).values()) else state)
        try:
            execution_geometry(session, data)
        except (AppError, CuttingError):
            state = "stale"
    created_at = data.get("created_at")
    if not created_at:
        created_at = session.scalar(select(AuditRow.created_at).where(AuditRow.dataset_id == row.dataset_id,
            AuditRow.object_id == row.id, AuditRow.action.in_(["cut.execution_recorded", "cut.production_recorded"]))
            .order_by(AuditRow.id).limit(1)) or ""
    return ExecutionSummary(dataset_id=row.dataset_id, execution_ref=row.id, execution_version=row.version,
        subject_type=scope.subject_type, subject_id=scope.subject_id, subject_revision=scope.subject_revision,
        parent_remnant_ids=list(scope.remnant_versions), production_recorded=bool(data.get("production_recorded")),
        source_execution_ref=data.get("source_execution_ref"),
        superseded_by_production_ref=derived.data["execution_ref"] if derived else None,
        progress=None if progress is None else {"version": progress.version, **progress.data},
        material_use_id=usage.id if usage else None, state=state, operator=data["operator"], note=data["note"], created_at=created_at,
        identity_version=identities.version if identities else 0)


@router.get("/cutting/executions", response_model=list[ExecutionSummary])
def list_executions(request: Request, dataset_id: str, subject_type: Literal["order", "basket"] | None = None,
                    subject_id: str | None = None, include_source_history: bool = False,
                    limit: Annotated[int, Query(ge=1, le=100)] = 20):
    with request.app.state.session_factory() as session:
        query = select(ObjectRow).where(ObjectRow.dataset_id == dataset_id, ObjectRow.kind == "cut_execution")
        if subject_type:
            query = query.where(ObjectRow.data["scope"]["subject_type"].as_string() == subject_type)
        if subject_id:
            query = query.where(ObjectRow.data["scope"]["subject_id"].as_string() == subject_id)
        summaries = [execution_summary(session, row) for row in session.scalars(query)]
        if not include_source_history:
            summaries = [s for s in summaries if s.state != "source_history"]
        priority = {"in_progress": 6, "ready_for_confirmation": 5, "prepared": 4,
                    "recorded": 3, "stale": 2, "consumed": 1, "source_history": 0}
        return sorted(summaries, key=lambda s: (priority[s.state], s.created_at, s.execution_ref), reverse=True)[:limit]


@router.get("/cutting/executions/{execution_ref}", response_model=ExecutionDetail)
def get_execution(request: Request, execution_ref: str, dataset_id: str):
    with request.app.state.session_factory() as session:
        row = get_object(session, dataset_id, "cut_execution", execution_ref)
        data = resolved_output_data(session, row.data)
        service = CuttingService(session)
        return {"summary": execution_summary(session, row), "scope": row.data["scope"],
            "parts": row.data["parts"], "actual_plan": row.data["actual_plan"],
            "remnants": [service.get_remnant(dataset_id, rid) for rid in row.data["scope"]["remnant_versions"]],
            "programs": data.get("production_programs", []), "output_sets": data.get("output_sets", [])}


@router.post("/cutting/executions/{execution_ref}/output-identities", response_model=OutputIdentityEvidence)
def correct_output_identities(execution_ref: str, body: OutputIdentityCommand, request: Request,
                              idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        def action():
            execution = get_object(session, body.dataset_id, "cut_execution", execution_ref)
            if session.scalar(select(MaterialUseRow.id).where(MaterialUseRow.dataset_id == body.dataset_id,
                    MaterialUseRow.execution_ref == execution_ref)):
                raise AppError(409, "EXECUTION_IMMUTABLE", "Учтённые физические выходы нельзя переименовать этой операцией.")
            if not execution.data.get("production_recorded"):
                raise AppError(422, "PRODUCTION_OUTPUTS_REQUIRED", "Сначала запишите фактический набор выходов.")
            working, version = reserve_output_identities(session, execution.data, body.operator, body.note,
                replacements=body.replacements, expected_version=body.expected_version)
            audit(session, body.dataset_id, "cut.output_identity_corrected", execution_ref, request.state.correlation_id,
                operator=body.operator, note=body.note, identity_version=version,
                output_sets=working.get("output_sets", []), physical_inventory_changed=False)
            return {"dataset_id": body.dataset_id, "execution_ref": execution_ref, "identity_version": version,
                    "output_sets": working.get("output_sets", []), "physical_inventory_changed": False}
        return idempotent(session, body.dataset_id, f"cut.output-identities:{execution_ref}", idempotency_key,
                          body.model_dump(mode="json"), action)
