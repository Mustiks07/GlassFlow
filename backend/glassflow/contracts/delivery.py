"""Read-only delivery of an already accepted immutable export."""

from typing import Literal

from pydantic import Field

from .common import DTO


class SavedRunSummary(DTO):
    run_id: str
    dataset_id: str
    source_dataset_id: str | None = None
    created_at: str | None = None
    status: Literal['running', 'completed', 'partial', 'blocked']
    accepted_export_id: str | None = None
    missing_modules: list[str] = Field(default_factory=list)


class DatasetRuns(DTO):
    dataset_id: str
    runs: list[SavedRunSummary]


class AcceptedDelivery(DTO):
    run_id: str
    export_id: str
    status: Literal["ready"] = "ready"
    files: dict[str, str]
    archive_url: str
    registry_url: str | None = None
    manifest_url: str
    actual_solver: dict
    requested_solver: dict
    caveat_ru: str = "Скачиваются сохранённые принятые байты. Реестр и паспорт отделены от пяти результатов."
