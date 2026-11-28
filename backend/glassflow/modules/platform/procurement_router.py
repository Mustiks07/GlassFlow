from fastapi import APIRouter, Header, Request
from sqlalchemy import select

from glassflow.contracts.procurement import (
    ProcurementCatalog,
    ProcurementCatalogUpdate,
    ProcurementPlan,
    ProcurementPlanCreate,
    ProcurementReceipt,
)
from glassflow.core.models import ObjectRow
from glassflow.core.uow import idempotent, write_transaction
from glassflow.modules.platform import procurement
from glassflow.modules.platform.imports import dataset

router = APIRouter(prefix="/procurement", tags=["procurement"])


@router.get("/catalog", response_model=ProcurementCatalog)
def catalog(dataset_id: str, request: Request):
    with request.app.state.session_factory() as session:
        return procurement.catalog(session, dataset_id)


@router.put("/catalog", response_model=ProcurementCatalog)
def update(body: ProcurementCatalogUpdate, request: Request, idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        return idempotent(session, body.dataset_id, "procurement.catalog", idempotency_key,
            body.model_dump(mode="json"), lambda: procurement.update_catalog(session, body, request.state.correlation_id))


@router.post("/plans", response_model=ProcurementPlan)
def create(body: ProcurementPlanCreate, request: Request, idempotency_key: str | None = Header(None)):
    # CPU packing holds no write transaction. Confirm the snapshot again before persistence.
    with request.app.state.session_factory() as session:
        data = procurement.propose(session, body)
    with write_transaction(request.app.state.session_factory) as session:
        return idempotent(session, body.dataset_id, "procurement.plan", idempotency_key,
            body.model_dump(mode="json"), lambda: procurement.save_proposal(session, body, data, request.state.correlation_id))


@router.get("/plans", response_model=list[ProcurementPlan])
def plans(dataset_id: str, request: Request):
    with request.app.state.session_factory() as session:
        dataset(session, dataset_id)
        return [procurement.load(session, dataset_id, row.id) for row in session.scalars(select(ObjectRow).where(
            ObjectRow.dataset_id == dataset_id, ObjectRow.kind == "procurement_plan"))]


@router.get("/plans/{procurement_id}", response_model=ProcurementPlan)
def plan(procurement_id: str, dataset_id: str, request: Request):
    with request.app.state.session_factory() as session:
        return procurement.load(session, dataset_id, procurement_id)


@router.post("/plans/{procurement_id}/receive")
def receive(procurement_id: str, body: ProcurementReceipt, request: Request, idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        return idempotent(session, body.dataset_id, f"procurement.receive:{procurement_id}", idempotency_key,
            body.model_dump(mode="json"), lambda: procurement.receive(session, procurement_id, body, request.state.correlation_id))
