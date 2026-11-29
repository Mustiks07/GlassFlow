"""Immutable, dataset-scoped printed-order bundles. Only the import writes state."""

import base64
import hashlib
from pathlib import PurePosixPath
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Header, Request, Response, UploadFile
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from glassflow.contracts.document_orders import (
    DocumentBundle,
    DocumentOrder,
    DocumentOrderLine,
    DocumentOrderSummary,
)
from glassflow.core.domain_sources import domain_error, intelligence
from glassflow.core.errors import AppError
from glassflow.core.models import ObjectRow, now
from glassflow.core.uow import (
    audit,
    canonical_hash,
    get_object,
    idempotency_record,
    idempotent,
    write_transaction,
)
from glassflow.modules.platform.imports import dataset, dataset_dto

from .reader import MAX_BYTES, parse, reconstruct

router = APIRouter(prefix="/document-orders", tags=["document-orders"])
_BUNDLES = "printed_order_bundle_v1"
_ORDERS = "printed_order_v1"
_BYTES = "printed_order_original_v1"
_OPERATION = "document_orders.import"


def workspace(session, dataset_id):
    row = dataset(session, dataset_id)
    if row.mode != "workspace":
        raise AppError(409, "WORKSPACE_REQUIRED", "Импортируйте документы в рабочую копию.")
    return row


def import_bundle(factory, dataset_id, filename, content, key, correlation):
    sha = hashlib.sha256(content).hexdigest()
    with factory() as session:
        row = workspace(session, dataset_id)
        kb_version = dataset_dto(row).kb_version
        bundle_id = canonical_hash({"sha256": sha, "kb_version": kb_version, "policy": "printed-order-v1"})
        payload = {"filename": filename, "sha256": sha}
        key = key if key is not None else canonical_hash({"bundle": bundle_id, "filename": filename})
        previous = idempotency_record(session, dataset_id, _OPERATION, key, payload)
        if previous:
            return previous.result
        kb = domain_error(lambda: intelligence(session).catalog_for(dataset_id).kb)
    # Parsing and pricing occur before acquiring the SQLite write lock, against this
    # exact catalog snapshot. Recheck the version inside the committing transaction.
    orders = reconstruct(parse(content), kb, bundle_id, sha)
    count = sum(order.line_count for order in orders)
    to_review = sum(order.review_required for order in orders)
    from_document = sum(line.price_source == "document" for order in orders for line in order.lines)
    warnings = []
    if to_review:
        warnings.append(f"Требуют сверки: {to_review} заказов.")
    if from_document:
        warnings.append(
            f"Позиций со ставкой из документа без однозначного подтверждения прайсом: {from_document}."
        )
    bundle = DocumentBundle(
        bundle_id=bundle_id,
        dataset_id=dataset_id,
        source_filename=filename,
        source_sha256=sha,
        kb_version=kb.version,
        order_count=len(orders),
        line_count=count,
        warnings=warnings,
    ).model_dump()
    summaries = [order.model_dump(include=set(DocumentOrderSummary.model_fields)) for order in orders]
    objects = [
        ObjectRow(
            dataset_id=dataset_id, kind=_ORDERS, id=f"{bundle_id}:{order.order_no}", data=order.model_dump()
        )
        for order in orders
    ]
    objects.extend(
        [
            ObjectRow(
                dataset_id=dataset_id,
                kind=_BYTES,
                id=bundle_id,
                data={"content": base64.b64encode(content).decode("ascii")},
            ),
            ObjectRow(
                dataset_id=dataset_id,
                kind=_BUNDLES,
                id=bundle_id,
                data={"bundle": bundle, "summaries": summaries, "created_at": now()},
            ),
        ]
    )
    with write_transaction(factory) as session:
        current = workspace(session, dataset_id)

        def commit():
            if dataset_dto(current).kb_version != kb.version:
                raise AppError(
                    409,
                    "KB_VERSION_CHANGED",
                    "Прайс изменился. Повторите импорт с текущей версией.",
                    retryable=True,
                )
            existing = session.get(ObjectRow, (dataset_id, _BUNDLES, bundle_id))
            if existing is not None:
                return existing.data["bundle"]
            session.add_all(objects)
            audit(
                session,
                dataset_id,
                _OPERATION,
                bundle_id,
                correlation,
                source_sha256=sha,
                kb_version=kb.version,
                order_count=len(orders),
                line_count=count,
            )
            return bundle

        return idempotent(session, dataset_id, _OPERATION, key, payload, commit)


@router.post("/import", response_model=DocumentBundle)
async def upload(
    request: Request,
    dataset_id: str = Form(...),
    file: UploadFile = File(...),
    idempotency_key: str | None = Header(None),
):
    try:
        filename = PurePosixPath((file.filename or "").replace("\\", "/")).name
        if (
            not filename.casefold().endswith(".csv")
            or len(filename) > 255
            or any(ord(ch) < 32 for ch in filename)
        ):
            raise AppError(422, "DOCUMENT_CSV_REQUIRED", "Выберите исходный CSV со строками заказов.")
        content = await file.read(MAX_BYTES + 1)
    finally:
        await file.close()
    if len(content) > MAX_BYTES:
        raise AppError(413, "DOCUMENT_CSV_TOO_LARGE", "Размер CSV превышает 8 МиБ.")
    return await run_in_threadpool(
        import_bundle,
        request.app.state.session_factory,
        dataset_id,
        filename,
        content,
        idempotency_key,
        request.state.correlation_id,
    )


@router.get("/bundles", response_model=list[DocumentBundle])
def bundles(request: Request, dataset_id: str):
    with request.app.state.session_factory() as session:
        dataset(session, dataset_id)
        # Fetch metadata only; original bytes and order detail live in separate objects.
        values = session.scalars(
            select(ObjectRow.data["bundle"])
            .where(
                ObjectRow.dataset_id == dataset_id,
                ObjectRow.kind == _BUNDLES,
            )
            .order_by(ObjectRow.data["created_at"].as_string().desc(), ObjectRow.id)
        ).all()
        return values


@router.get("/bundles/{bundle_id}/source")
def source(request: Request, bundle_id: str, dataset_id: str):
    with request.app.state.session_factory() as session:
        bundle = get_object(session, dataset_id, _BUNDLES, bundle_id).data["bundle"]
        content = get_object(session, dataset_id, _BYTES, bundle_id).data["content"]
    name = quote(bundle["source_filename"], safe="")
    return Response(
        base64.b64decode(content),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{name}",
            "X-Content-SHA256": bundle["source_sha256"],
        },
    )


def sort_key(row):
    number = row["order_no"]
    if number.isascii() and number.isdigit():
        return 0, int(number), number
    return 1, 0, number.casefold()


@router.get("", response_model=list[DocumentOrderSummary])
def list_orders(request: Request, dataset_id: str, bundle_id: str, search: str = ""):
    with request.app.state.session_factory() as session:
        rows = get_object(session, dataset_id, _BUNDLES, bundle_id).data["summaries"]
    needle = search.strip().casefold()
    return sorted(
        (
            row
            for row in rows
            if any(needle in row[key].casefold() for key in ("order_no", "customer", "manager"))
        ),
        key=sort_key,
    )


@router.get("/bundles/{bundle_id}/orders/{order_no}", response_model=DocumentOrder)
@router.get("/{order_no}", response_model=DocumentOrder)
def order_detail(request: Request, order_no: str, dataset_id: str, bundle_id: str):
    with request.app.state.session_factory() as session:
        return get_object(session, dataset_id, _ORDERS, f"{bundle_id}:{order_no}").data


@router.get("/{order_no}/lines/{line}", response_model=DocumentOrderLine)
def order_line(request: Request, order_no: str, line: int, dataset_id: str, bundle_id: str):
    order = order_detail(request, order_no, dataset_id, bundle_id)
    for item in order["lines"]:
        if item["line"] == line:
            return item
    raise AppError(404, "DOCUMENT_LINE_NOT_FOUND", "В этом заказе такой позиции нет.")
