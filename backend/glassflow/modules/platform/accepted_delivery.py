"""Retrieve pinned accepted bytes without invoking exporters, workers or validators."""

import hashlib
import io
import json
import zipfile
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import Response
from sqlalchemy import func, or_, select

from glassflow.contracts.delivery import AcceptedDelivery, DatasetRuns, SavedRunSummary
from glassflow.core.errors import AppError
from glassflow.core.models import JobRow, ObjectRow
from glassflow.modules.insights.passports import passport
from glassflow.modules.platform.imports import dataset
from glassflow.modules.platform.public_facts import actual_solver
from glassflow.modules.platform.runs import MODULE_FILES, find_run, run_view

router = APIRouter(tags=["delivery"])


@router.get('/datasets/{dataset_id}/runs', response_model=DatasetRuns)
def saved_runs(dataset_id: str, request: Request):
    """Discover persisted run references, checking immutable bytes only when opened."""
    with request.app.state.session_factory() as session:
        dataset(session, dataset_id)
        rows = session.scalars(select(ObjectRow).where(ObjectRow.kind == 'run', or_(
            ObjectRow.dataset_id == dataset_id,
            ObjectRow.data['source_dataset_id'].as_string() == dataset_id))).all()
        summaries = []
        for row in rows:
            view = run_view(session, row.id)
            created = row.data.get('created_at') or session.scalar(select(func.min(JobRow.created_at)).where(
                JobRow.run_id == row.id, JobRow.dataset_id == row.dataset_id))
            summaries.append(SavedRunSummary(run_id=row.id, dataset_id=row.dataset_id,
                source_dataset_id=row.data.get('source_dataset_id'), created_at=created,
                status=view['status'], missing_modules=view['missing_modules'],
                accepted_export_id=row.data.get('accepted_export_id')))
        summaries.sort(key=lambda summary: (summary.created_at or '', summary.run_id), reverse=True)
        return DatasetRuns(dataset_id=dataset_id, runs=summaries)


def accepted_bytes(session, data_dir, run_id):
    run = find_run(session, run_id)
    value = passport(session, data_dir, run_id, run.dataset_id, "accepted")
    root = (Path(data_dir) / "exports" / run_id).resolve()
    directory = (root / value.export_id).resolve()
    try:
        if directory.parent != root:
            raise ValueError("export path")
        content = {}
        for name, expected in value.files.items():
            target = (directory / name).resolve()
            if target.parent != directory:
                raise ValueError("file path")
            payload = target.read_bytes()
            if hashlib.sha256(payload).hexdigest() != expected:
                raise ValueError("artifact changed")
            content[name] = payload
        content["manifest.json"] = (directory / "manifest.json").read_bytes()
        if json.loads(content['manifest.json']) != value.manifest:
            raise ValueError('manifest changed')
    except (OSError, ValueError):
        raise AppError(409, "EXPORT_INTEGRITY", "Принятые файлы изменены или недоступны.") from None
    return value, content


@router.get("/runs/{run_id}/accepted-result", response_model=AcceptedDelivery)
def accepted_result(run_id: str, request: Request):
    with request.app.state.session_factory() as session:
        value, content = accepted_bytes(session, request.app.state.data_dir, run_id)
    base = f"/api/v1/runs/{run_id}"
    urls = {name: f"{base}/files/{value.export_id}/{name}" for name in content}
    return AcceptedDelivery(run_id=run_id, export_id=value.export_id, files=urls,
        archive_url=f"{base}/accepted-result/archive.zip",
        registry_url=urls.get("buyers_top50.csv"), manifest_url=urls["manifest.json"],
        actual_solver=actual_solver(value.manifest),
        requested_solver=value.manifest.get("requested_solver", value.manifest.get("solver", {})))


@router.get("/runs/{run_id}/accepted-result/archive.zip")
def accepted_archive(run_id: str, request: Request):
    with request.app.state.session_factory() as session:
        value, content = accepted_bytes(session, request.app.state.data_dir, run_id)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in sorted(content.items()):
            info = zipfile.ZipInfo(f"results/{name}" if name in MODULE_FILES.values() else name,
                                   date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, payload)
    return Response(content=buffer.getvalue(), media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="GlassFlow-accepted-{value.export_id}.zip"'})
