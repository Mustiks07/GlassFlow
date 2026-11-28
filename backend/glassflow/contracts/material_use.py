"""U06 immutable confirmation evidence, separate from plans, reserves and revenue."""

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from .common import DTO, DatasetRequest, Identifier, MoneyString, NonnegativeInt


class MaterialUseRequest(DatasetRequest):
    subject_type: Literal["order", "basket"]
    subject_id: Identifier
    expected_version: NonnegativeInt
    execution_ref: Identifier
    execution_version: NonnegativeInt
    operator: Identifier
    note: str = Field(default="", max_length=2000)
    discrepancy_reason: str = Field(default="", max_length=2000)
    return_untouched_remnants: list[Identifier] = Field(default_factory=list)
    untouched_return_confirmed: bool = False

    def idempotency_payload(self):
        payload = self.model_dump(mode="json")
        if not self.return_untouched_remnants and not self.untouched_return_confirmed:
            # Preserve transport replay of requests stored before this additive feature.
            payload.pop("return_untouched_remnants")
            payload.pop("untouched_return_confirmed")
        return payload


class MaterialUseScope(DatasetRequest):
    subject_type: Literal["order", "basket"]
    subject_id: Identifier
    subject_revision: NonnegativeInt
    facts_hash: Identifier
    reservation_id: Identifier
    remnant_versions: dict[str, NonnegativeInt]


class MaterialUseAssessment(DTO):
    scope: MaterialUseScope
    execution_ref: Identifier
    execution_version: NonnegativeInt
    planned_area_mm2: NonnegativeInt
    actual_area_mm2: NonnegativeInt
    planned_material_value_tg: MoneyString
    actual_material_value_tg: MoneyString
    validation_ref: Identifier
    material_price_version: Identifier
    requested_geometry_difference_part_ids: list[Identifier] = Field(default_factory=list)
    unused_remnant_ids: list[Identifier] = Field(default_factory=list)


class MaterialUseReceipt(DTO):
    assessment: MaterialUseAssessment
    confirmation_id: Identifier
    source_event_ref: Identifier
    reservation_state: Literal["consumed", "consumed_with_returns"]
    post_remnant_versions: dict[str, NonnegativeInt]
    confirmed_at: str
    released_unused_remnant_ids: list[Identifier] = Field(default_factory=list)

    @field_validator("confirmed_at")
    @classmethod
    def timestamp(cls, value):
        if datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is None:
            raise ValueError("Timezone required for the physical confirmation event")
        return value


class MaterialUseRecord(DatasetRequest):
    usage_id: Identifier
    receipt: MaterialUseReceipt
    operator: str
    note: str
    discrepancy_reason: str
    created_at: str
    receipt_hash: str
    untouched_return_confirmed: bool = False


class MaterialUseSummary(DatasetRequest):
    confirmation_count: int
    planned_area_mm2: int
    actual_area_mm2: int
    planned_material_value_tg: str
    actual_material_value_tg: str
    usage_ids: list[str]
    source_event_refs: list[str]
    definition: str = "Подтвержденная оценка использованного материала; не выручка, прибыль или дополнительная к baseline выгода"
