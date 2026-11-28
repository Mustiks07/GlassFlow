from fastapi import APIRouter, Header, Request
from sqlalchemy import select

from glassflow.contracts.recovery import (
    RecoveryConfirm,
    RecoveryEvent,
    RecoveryEventCreate,
    RecoveryInspectionConfirm,
    RecoveryRepair,
    RecoveryResolveHold,
)
from glassflow.core.models import ObjectRow
from glassflow.core.uow import idempotent, write_transaction
from glassflow.modules.platform import recovery
from glassflow.modules.platform.imports import dataset

router = APIRouter(prefix="/recovery/events", tags=["recovery"])


@router.post("", response_model=RecoveryEvent)
def create(body: RecoveryEventCreate, request: Request, idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        return idempotent(session, body.dataset_id, "recovery.event", idempotency_key, body.model_dump(mode="json"),
            lambda: recovery.create(session, body, request.app.state.services, request.state.correlation_id))


@router.get("", response_model=list[RecoveryEvent])
def events(dataset_id: str, request: Request):
    with request.app.state.session_factory() as session:
        dataset(session, dataset_id)
        return [recovery.load(session, dataset_id, row.id) for row in session.scalars(select(ObjectRow).where(
            ObjectRow.dataset_id == dataset_id, ObjectRow.kind == "recovery_event"))]


@router.get("/{event_id}", response_model=RecoveryEvent)
def event(event_id: str, dataset_id: str, request: Request):
    with write_transaction(request.app.state.session_factory) as session:
        return recovery.refresh(session, dataset_id, event_id, request.state.correlation_id)


@router.post("/{event_id}/resolve-hold", response_model=RecoveryEvent)
def resolve(event_id: str, body: RecoveryResolveHold, request: Request, idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        return idempotent(session, body.dataset_id, f"recovery.resolve-hold:{event_id}", idempotency_key,
            body.model_dump(mode="json"), lambda: recovery.resolve_hold(session, event_id, body,
                request.app.state.services, request.state.correlation_id))


@router.post("/{event_id}/inspect-retract", response_model=RecoveryEvent)
def inspect_retract(event_id: str, body: RecoveryInspectionConfirm, request: Request,
                    idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        return idempotent(session, body.dataset_id, f"recovery.inspect-retract:{event_id}", idempotency_key,
            body.model_dump(mode="json"), lambda: recovery.inspect_and_retract(session, event_id, body,
                request.state.correlation_id))


@router.post("/{event_id}/solve", response_model=RecoveryEvent)
def solve(event_id: str, body: RecoveryRepair, request: Request, idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        return idempotent(session, body.dataset_id, f"recovery.solve:{event_id}", idempotency_key,
            body.model_dump(mode="json"), lambda: recovery.repair(session, event_id, body,
                request.app.state.services, request.state.correlation_id))


@router.post("/{event_id}/confirm", response_model=RecoveryEvent)
def confirm(event_id: str, body: RecoveryConfirm, request: Request, idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        return idempotent(session, body.dataset_id, f"recovery.confirm:{event_id}", idempotency_key,
            body.model_dump(mode="json"), lambda: recovery.confirm(session, event_id, body,
                request.app.state.services, request.state.correlation_id))
