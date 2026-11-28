"""Confirmed format facts and NEW proposals, separate from official source stock."""

from typing import Literal

from pydantic import Field, model_validator

from .common import DTO, DatasetRequest, Dimensions, Identifier, MoneyString, NonnegativeInt
from .cutting import Placement


class SheetFormat(DTO):
    format_id: Identifier
    material_id: Identifier
    dimensions: Dimensions
    price_per_sheet_tg: MoneyString | None = None
    evidence_basis: str = Field(min_length=1, max_length=1000)
    price_basis: str = Field(default="", max_length=1000)
    ready_tempered_product: bool = False

    @model_validator(mode="after")
    def evidence(self):
        if not self.evidence_basis.strip() or (self.price_per_sheet_tg is not None and not self.price_basis.strip()):
            raise ValueError("Confirmed format and any supplied sheet price require their own evidence")
        return self


class ProcurementCatalogUpdate(DatasetRequest):
    expected_version: NonnegativeInt
    operator: Identifier
    human_confirmed: Literal[True]
    formats: list[SheetFormat] = Field(max_length=100)

    @model_validator(mode="after")
    def unique_formats(self):
        if len({r.format_id for r in self.formats}) != len(self.formats):
            raise ValueError("Format identifiers must be unique")
        return self


class ProcurementCatalog(DatasetRequest):
    version: NonnegativeInt
    formats: list[SheetFormat]
    operator: str | None = None
    updated_at: str | None = None


class ProcurementPlanCreate(DatasetRequest):
    plan_id: Identifier
    revision: NonnegativeInt
    catalog_version: NonnegativeInt
    inventory_version: str = Field(min_length=1)


class ProposedSheet(DTO):
    sheet_id: Identifier
    format: SheetFormat
    part_ids: list[str]
    placements: list[Placement]
    proposed_remaining_area_mm2: NonnegativeInt


class ProcurementPlan(ProcurementPlanCreate):
    procurement_id: str
    version: NonnegativeInt
    created_at: str
    catalog_snapshot: ProcurementCatalog
    source_hashes: dict[str, str]
    sheets: list[ProposedSheet]
    unresolved_part_ids: list[str]
    total_sheet_price_tg: str | None
    status: Literal["proposed", "needs_data", "partially_received", "received"]
    received_sheet_ids: list[str] = Field(default_factory=list)
    validation_ref: str
    input_hash: str
    warnings: list[str]
    official_coverage_delta: Literal[0] = 0
    supplier_order_sent: Literal[False] = False


class ReceiptInspection(DTO):
    sheet_id: Identifier
    material_id: Identifier
    dimensions: Dimensions
    defect: bool


class ProcurementReceipt(DatasetRequest):
    expected_version: NonnegativeInt
    receipt_ref: Identifier
    sheet_ids: list[Identifier] = Field(min_length=1, max_length=1000)
    operator: Identifier
    human_confirmed_received: Literal[True]
    human_confirmed_inspection: Literal[True]
    inspections: list[ReceiptInspection] = Field(min_length=1, max_length=1000)
    location_raw: str = Field(min_length=1, max_length=256)
    note: str = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def unique_sheets(self):
        if len(set(self.sheet_ids)) != len(self.sheet_ids):
            raise ValueError("Each physical sheet can be received only once")
        if len({r.sheet_id for r in self.inspections}) != len(self.inspections) or {
                r.sheet_id for r in self.inspections} != set(self.sheet_ids):
            raise ValueError("Every received sheet requires its own actual inspection")
        if not self.note.strip() or not self.location_raw.strip():
            raise ValueError("Receiving needs a warehouse location and confirmation note")
        return self
