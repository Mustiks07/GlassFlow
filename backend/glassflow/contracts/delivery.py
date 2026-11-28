"""Read-only delivery of an already accepted immutable export."""

from typing import Literal

from .common import DTO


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
