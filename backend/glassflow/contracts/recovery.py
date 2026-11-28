"""Observed physical changes and versioned recovery without rewriting executed work."""

from typing import Literal

from pydantic import Field, model_validator

from .common import DTO, DatasetRequest, Dimensions, Identifier, NonnegativeInt
from .cutting import ScenarioSolveRequest


class MeasurementInterval(DTO):
    low: Dimensions
    high: Dimensions
    operator_basis: str = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def ordered(self):
        if (self.low.length_mm > self.high.length_mm or self.low.width_mm > self.high.width_mm
                or not self.operator_basis.strip()):
            raise ValueError("An operator-confirmed interval must have ordered limits and a basis")
        return self


class RecoveryEventCreate(DatasetRequest):
    event_kind: Literal["measurement", "defect", "unavailable", "recheck"]
    remnant_id: Identifier | None = None
    expected_remnant_version: NonnegativeInt | None = None
    dimensions: Dimensions | None = None
    measurement_interval: MeasurementInterval | None = None
    operator: Identifier
    note: str = Field(min_length=1, max_length=1000)
    human_confirmed: Literal[True]

    @model_validator(mode="after")
    def coherent(self):
        if not self.note.strip():
            raise ValueError("Describe the observed change")
        if self.event_kind != "recheck" and (self.remnant_id is None or self.expected_remnant_version is None):
            raise ValueError("A physical change requires a remnant and its expected version")
        if self.event_kind == "measurement" and self.dimensions is None:
            raise ValueError("A measurement requires dimensions")
        if self.dimensions is not None and self.event_kind != "measurement":
            raise ValueError("Dimensions belong to a measurement event")
        if self.measurement_interval is not None:
            if self.event_kind != "measurement":
                raise ValueError("An interval belongs to a measurement event")
            lo, hi, d = self.measurement_interval.low, self.measurement_interval.high, self.dimensions
            if not (lo.length_mm <= d.length_mm <= hi.length_mm and lo.width_mm <= d.width_mm <= hi.width_mm):
                raise ValueError("Nominal dimensions must lie within the operator interval")
        return self


class RecoveryDependency(DTO):
    subject_type: str
    subject_id: str
    previous_version: int
    current_version: int
    state_before: str
    state_after: str
    immutable: bool
    action_needed: str


class RecoveryEvent(RecoveryEventCreate):
    event_id: str
    version: NonnegativeInt
    created_at: str
    status: Literal["assessed", "needs_human", "repairing", "proposed", "resolved"]
    domain_change_applied: bool
    hold_active: bool
    before_inventory_version: str
    after_inventory_version: str
    kb_version: str
    dependencies: list[RecoveryDependency]
    impact: dict | None = None
    interval_impact: dict | None = None
    repair_job_id: str | None = None
    scenario_id: str | None = None
    selected_candidate_id: str | None = None
    physical_reconciliation_required: bool = False
    observation_retracted: bool = False
    notes: list[str]


class RecoveryAction(DatasetRequest):
    expected_version: NonnegativeInt
    operator: Identifier
    note: str = Field(min_length=1, max_length=1000)
    human_confirmed: Literal[True]


class RecoveryResolveHold(RecoveryAction):
    expected_remnant_version: NonnegativeInt


class RecoveryInspectionConfirm(RecoveryResolveHold):
    confirmed_dimensions: Dimensions
    confirmed_defect: bool
    observation_retracted: Literal[True]


class RecoveryRepair(RecoveryAction):
    scenario: ScenarioSolveRequest


class RecoveryConfirm(RecoveryAction):
    scenario_id: Identifier
    scenario_version: NonnegativeInt
    candidate_id: Identifier
    expected_remnant_versions: dict[str, NonnegativeInt]
    owner_context: Identifier
