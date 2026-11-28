"""U07 shared scenario inputs. Decimal strings, measured labor and explicit assumptions."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator

from .common import DTO, DatasetRequest, Identifier, MoneyString, NonnegativeInt


def interval_seconds(start: str, end: str) -> Decimal:
    first = datetime.fromisoformat(start.replace("Z", "+00:00"))
    last = datetime.fromisoformat(end.replace("Z", "+00:00"))
    if first.tzinfo is None or last.tzinfo is None:
        raise ValueError("Measured intervals require timezone")
    delta = last - first
    return Decimal(delta.days * 86400 + delta.seconds) + Decimal(delta.microseconds) / 1_000_000


class LaborStudy(DTO):
    task_id: Identifier
    protocol: str = Field(min_length=1, max_length=1000)
    observer: Identifier
    operator: Identifier
    measured_at: str
    start_definition: str = Field(min_length=1, max_length=1000)
    end_definition: str = Field(min_length=1, max_length=1000)
    task_input_ref: str = Field(min_length=1)
    manual_result_ref: str = Field(min_length=1)
    app_result_ref: str = Field(min_length=1)
    manual_started_at: str
    manual_finished_at: str
    app_started_at: str
    app_finished_at: str
    manual_active_seconds: MoneyString
    app_active_seconds: MoneyString
    manual_error_count: NonnegativeInt
    app_error_count: NonnegativeInt
    manual_rework_seconds: MoneyString
    app_rework_seconds: MoneyString

    @model_validator(mode="after")
    def measured_intervals(self):
        for mode in ("manual", "app"):
            elapsed = interval_seconds(getattr(self, f"{mode}_started_at"), getattr(self, f"{mode}_finished_at"))
            active = Decimal(getattr(self, f"{mode}_active_seconds"))
            rework = Decimal(getattr(self, f"{mode}_rework_seconds"))
            if (elapsed <= 0 or not 0 < active <= elapsed
                    or rework > active):
                raise ValueError("Real paired intervals require timezone, positive active time within elapsed time, rework included")
        return self


class DecimalRange(DTO):
    low: MoneyString
    high: MoneyString

    @model_validator(mode="after")
    def ordered(self):
        if Decimal(self.low) > Decimal(self.high):
            raise ValueError("Sensitivity low must not exceed high")
        return self


class EconomicSensitivity(DTO):
    monthly_operations: DecimalRange | None = None
    monthly_dataset_multiplier: DecimalRange | None = None
    hourly_rate_tg: DecimalRange | None = None
    material_use_fraction: DecimalRange | None = None


class EconomicInputs(DTO):
    measurement_status: Literal["supplied_measurements", "synthetic"]
    labor_studies: list[LaborStudy] = Field(min_length=10, max_length=1000)
    final_material_value_tg: MoneyString
    baseline_material_value_tg: MoneyString
    baseline_validation_ref: str = Field(min_length=1)
    final_validation_ref: str = Field(min_length=1)
    baseline_description: str = Field(min_length=1, max_length=1000)
    monthly_dataset_multiplier: MoneyString
    monthly_operations: MoneyString
    hourly_rate_tg: MoneyString
    hourly_rate_basis: str = Field(min_length=1, max_length=1000)
    monthly_volume_basis: str = Field(min_length=1, max_length=1000)
    ai_monthly_tg: MoneyString
    ai_cost_basis: str = Field(min_length=1, max_length=1000)
    hosting_monthly_tg: MoneyString
    support_monthly_tg: MoneyString
    implementation_tg: MoneyString
    implementation_basis: str = Field(min_length=1, max_length=1000)
    material_use_fraction: MoneyString = "1"
    material_use_basis: str = Field(default="Сценарное допущение: весь прирост оценки используется", min_length=1, max_length=1000)
    confirmed_material_use_value_tg: MoneyString | None = None
    confirmed_material_use_ref: str | None = None
    potential_remnant_sale_tg: MoneyString = "0"
    actual_sale_revenue_tg: MoneyString | None = None
    actual_sale_ref: str | None = None
    sensitivity: EconomicSensitivity = Field(default_factory=EconomicSensitivity)

    @model_validator(mode="after")
    def evidence_consistency(self):
        if len({s.task_id for s in self.labor_studies}) != len(self.labor_studies):
            raise ValueError("Ten distinct paired tasks required")
        if not 0 <= Decimal(self.material_use_fraction) <= 1:
            raise ValueError("Material use fraction must be between0 and1")
        if self.sensitivity.material_use_fraction and Decimal(self.sensitivity.material_use_fraction.high) > 1:
            raise ValueError("Sensitivity material use fraction cannot exceed1")
        for value, ref in ((self.confirmed_material_use_value_tg, self.confirmed_material_use_ref),
                           (self.actual_sale_revenue_tg, self.actual_sale_ref)):
            if (value is None) != (not bool(ref)):
                raise ValueError("Confirmed use/actual sale need both value and explicit evidence reference")
        for field in ("monthly_operations", "monthly_dataset_multiplier", "hourly_rate_tg", "material_use_fraction"):
            interval = getattr(self.sensitivity, field)
            if interval and not Decimal(interval.low) <= Decimal(getattr(self, field)) <= Decimal(interval.high):
                raise ValueError("Central assumptions must lie inside sensitivity bounds")
        return self


class EconomicsCreate(DatasetRequest):
    name: str = Field(min_length=1, max_length=200)
    inputs: EconomicInputs


class EconomicsUpdate(DatasetRequest):
    expected_version: NonnegativeInt
    inputs: EconomicInputs


class EconomicResult(DTO):
    planned_material_value_tg: str
    baseline_material_value_tg: str
    planned_material_delta_tg: str
    material_delta_tg: str
    labor_effect_tg: str
    monthly_costs_tg: str
    scenario_net_effect_tg: str
    payback_months: str | None
    manual_median_seconds: str
    app_median_seconds: str
    paired_saved_median_seconds: str
    paired_saved_min_seconds: str
    paired_saved_max_seconds: str
    study_count: int
    manual_error_count: int
    app_error_count: int
    confirmed_material_use_value_tg: str | None
    potential_remnant_sale_tg: str
    actual_sale_revenue_tg: str | None
    net_range_low_tg: str
    net_range_high_tg: str


class EconomicsScenario(EconomicsCreate):
    scenario_id: str
    version: NonnegativeInt
    formula_version: Literal["economics-v2"] = "economics-v2"
    source_hashes: dict[str, str]
    input_hash: str
    result_hash: str
    results: EconomicResult
    created_at: str
    competition_release_eligible: Literal[False] = False


class EconomicAssumptions(DTO):
    monthly_dataset_multiplier: MoneyString
    monthly_operations: MoneyString
    hourly_rate_tg: MoneyString
    hourly_rate_basis: str = Field(min_length=1, max_length=1000)
    monthly_volume_basis: str = Field(min_length=1, max_length=1000)
    ai_monthly_tg: MoneyString
    ai_cost_basis: str = Field(min_length=1, max_length=1000)
    hosting_monthly_tg: MoneyString
    support_monthly_tg: MoneyString
    implementation_tg: MoneyString
    implementation_basis: str = Field(min_length=1, max_length=1000)
    material_use_fraction: MoneyString
    material_use_basis: str = Field(min_length=1, max_length=1000)
    sensitivity: EconomicSensitivity = Field(default_factory=EconomicSensitivity)

    @model_validator(mode="after")
    def bounds(self):
        if not 0 <= Decimal(self.material_use_fraction) <= 1:
            raise ValueError("Material use fraction must be between0 and1")
        for field in ("monthly_operations", "monthly_dataset_multiplier", "hourly_rate_tg", "material_use_fraction"):
            interval = getattr(self.sensitivity, field)
            if interval and not Decimal(interval.low) <= Decimal(getattr(self, field)) <= Decimal(interval.high):
                raise ValueError("Central assumptions must lie inside sensitivity bounds")
        return self


class EconomicsWizardCreate(DatasetRequest):
    name: str = Field(min_length=1, max_length=200)
    baseline_ref: str
    final_ref: str
    study_id: str
    study_version: NonnegativeInt
    assumptions: EconomicAssumptions


class EconomicSource(DTO):
    reference: str
    label: str
    comparison_key: str
    material_value_tg: str
    plan_id: str
    revision: NonnegativeInt
    dataset_id: str
    run_id: str | None = None
    created_at: str | None = None


class EconomicSources(DatasetRequest):
    results: list[EconomicSource]
    warnings: list[str] = Field(default_factory=list)


class EconomicProjectionCreate(DatasetRequest):
    """An explicit assumption model, never fabricated LaborStudy rows."""

    name: str = Field(min_length=1, max_length=200)
    baseline_ref: str = Field(min_length=1)
    final_ref: str = Field(min_length=1)
    assumptions: EconomicAssumptions
    assumed_saved_seconds: str | None = Field(default=None, pattern=r"^-?\d+(?:\.\d+)?$")
    labor_assumption_basis: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def explicit_assumptions(self):
        if self.assumed_saved_seconds is not None and not self.labor_assumption_basis.strip():
            raise ValueError("Assumed labor saving requires an explicit basis")
        interval = self.assumptions.sensitivity.material_use_fraction
        if interval and Decimal(interval.high) > 1:
            raise ValueError("Material use fraction cannot exceed one")
        return self


class EconomicProjectionResult(DTO):
    final_material_value_tg: str
    baseline_material_value_tg: str
    material_delta_per_dataset_tg: str
    monthly_material_effect_tg: str
    labor_capacity_value_tg: str | None
    labor_status: Literal["assumption", "not_included"]
    monthly_costs_tg: str
    scenario_net_effect_tg: str
    payback_months: str | None
    net_range_low_tg: str
    net_range_high_tg: str
    confirmed_cash_savings_tg: None = None


class EconomicProjection(EconomicProjectionCreate):
    projection_id: str
    version: Literal[0] = 0
    created_at: str
    formula_version: Literal["economics-projection-v1"] = "economics-projection-v1"
    evidence_mode: Literal["explicit_assumptions"] = "explicit_assumptions"
    comparison_key: str
    source_hashes: dict[str, str]
    input_hash: str
    result_hash: str
    results: EconomicProjectionResult
    warnings: list[str]
    measured_release_eligible: Literal[False] = False
