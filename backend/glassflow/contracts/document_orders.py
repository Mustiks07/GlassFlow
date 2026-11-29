"""Read-only comparison of printed customer orders with their reconstructed line amounts."""

from .common import DTO


class DocumentBundle(DTO):
    bundle_id: str
    dataset_id: str
    source_filename: str
    source_sha256: str
    kb_version: str
    order_count: int
    line_count: int
    warnings: list[str]
    calculation_policy: str = "printed-order-v1"


class DocumentOrderSummary(DTO):
    order_no: str
    date: str
    manager: str
    customer: str
    line_count: int
    declared_total_tg: str
    computed_total_tg: str | None
    review_required: bool


class DocumentOrderLine(DTO):
    line: int
    item: str
    code: str
    unit: str
    pieces: int
    height_mm: str | None
    width_mm: str | None
    declared_qty: str
    computed_qty: str | None
    area_per_piece_m2: str | None
    declared_price_tg: str
    computed_price_tg: str | None
    declared_sum_tg: str
    computed_sum_tg: str | None
    declared_order_total_tg: str
    price_source: str
    source_row: int
    material_source_row: int | None
    perimeter_per_piece_m: str | None
    edge_rate_per_m_tg: str | None
    price_basis: str
    evidence_ref: str
    warnings: list[str]


class DocumentOrder(DocumentOrderSummary):
    bundle_id: str
    source_sha256: str
    kb_version: str
    lines: list[DocumentOrderLine]
    warnings: list[str]
