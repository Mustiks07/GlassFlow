import tempfile
from pathlib import Path

from fastapi import APIRouter, Header, Request, Response
from sqlalchemy import select

from glassflow.contracts.economics import EconomicProjection, EconomicProjectionCreate
from glassflow.core.errors import AppError
from glassflow.core.models import ObjectRow
from glassflow.core.uow import idempotent, write_transaction
from glassflow.modules.platform import economic_projections
from glassflow.modules.platform.imports import dataset
from glassflow.modules.platform.projection_report import build_projection

router = APIRouter(prefix="/economics/projections", tags=["economics"])


@router.post("", response_model=EconomicProjection)
def create(body: EconomicProjectionCreate, request: Request, idempotency_key: str | None = Header(None)):
    with write_transaction(request.app.state.session_factory) as session:
        return idempotent(session, body.dataset_id, "economics.projection", idempotency_key,
            body.model_dump(mode="json"), lambda: economic_projections.create(session, body,
                request.app.state.services, request.app.state.data_dir, request.state.correlation_id))


@router.get("", response_model=list[EconomicProjection])
def list_projections(dataset_id: str, request: Request):
    with request.app.state.session_factory() as session:
        dataset(session, dataset_id)
        return [economic_projections.load(session, dataset_id, row.id) for row in session.scalars(
            select(ObjectRow).where(ObjectRow.dataset_id == dataset_id, ObjectRow.kind == "economic_projection"))]


@router.get("/{projection_id}", response_model=EconomicProjection)
def get(projection_id: str, dataset_id: str, request: Request):
    with request.app.state.session_factory() as session:
        return economic_projections.load(session, dataset_id, projection_id)


@router.get("/{projection_id}/pdf", response_class=Response)
def pdf(projection_id: str, dataset_id: str, request: Request):
    with request.app.state.session_factory() as session:
        value = economic_projections.load(session, dataset_id, projection_id)
    font = next((p for p in (Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")) if p.is_file()), None)
    if font is None:
        raise AppError(503, "REPORT_FONT_MISSING", "Нет шрифта с поддержкой кириллицы.")
    with tempfile.TemporaryDirectory(prefix="glassflow-projection-") as temporary:
        destination = Path(temporary) / "economics.pdf"
        try:
            build_projection(value, destination, font)
        except ValueError:
            raise AppError(422, "REPORT_LAYOUT_TOO_LARGE", "Сократите основания для читаемой одной страницы.") from None
        content = destination.read_bytes()
    return Response(content, media_type="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="economics-scenario.pdf"',
        "X-GlassFlow-Input-Hash": value.input_hash, "X-GlassFlow-Result-Hash": value.result_hash})
