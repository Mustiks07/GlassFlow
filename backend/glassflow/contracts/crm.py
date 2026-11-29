from datetime import UTC, datetime
from typing import Literal

from pydantic import Field, field_validator

from .common import DTO, DatasetRequest, Dimensions, Identifier, MoneyString


class RankRequest(DatasetRequest):
    policy: Literal["reference", "validated_model"] = "reference"


class RankedApplication(DTO):
    app_id: str
    client_id: str
    priority: float
    reasons: list[str]


class Ranking(DTO):
    rows: list[RankedApplication]
    unique_client_count: int
    policy: str
    observed_precision: float | None = None
    policy_version: str = "reference-v1"
    grouped_clients: dict[str, list[str]] = Field(default_factory=dict)
    target_definition: str = "Новое обращение в течение 60 дней; не покупка и не выручка"


class SubjectRankRequest(DatasetRequest):
    quote_id: Identifier
    quote_revision: int = Field(ge=1, strict=True)
    limit: int = Field(default=25, ge=1, le=25)


class SubjectApplication(RankedApplication):
    source_app_id: str
    product_group: str


class SubjectRanking(Ranking):
    rows: list[SubjectApplication]
    quote_id: str
    quote_revision: int
    product_group: str | None
    group_basis: str
    no_evidence_reason: str | None = None


class ReminderRequest(DatasetRequest):
    recipient_client_id: Identifier
    source_app_ids: list[str]
    subject_type: Literal["interest", "quote_example", "specific_remnant"]
    subject_ref: str | None = None
    due_at: str | None = None
    owner: str
    subject_version: int | None = Field(default=None, ge=0, strict=True)
    compatibility_ref: str | None = None
    compatibility_version: int | None = Field(default=None, ge=0, strict=True)
    text: str = Field(default="", max_length=4000)
    active_period: str | None = Field(default=None, max_length=100)

    @field_validator("due_at")
    @classmethod
    def utc_timestamp(cls, value):
        if value is None:
            return None
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if moment.tzinfo is None:
            raise ValueError("Нужен timestamp с часовым поясом")
        return moment.astimezone(UTC).isoformat()


class Reminder(ReminderRequest):
    reminder_id: str
    version: int
    state: Literal["draft", "scheduled", "due", "done", "cancelled", "stale"]
    stale_reason: str | None = None


class ReminderUpdate(DTO):
    dataset_id: Identifier
    expected_version: int = Field(ge=0, strict=True)
    due_at: str | None = None
    owner: str | None = None
    text: str | None = Field(default=None, max_length=4000)
    state: Literal["done"] | None = None


class MetricEvidence(DTO):
    numerator: str | None
    denominator: int
    source_app_ids: list[str]
    known_app_ids: list[str]
    source_rows: list[int]
    total: int
    completeness: float | None
    definition: str


class Ratio(DTO):
    numerator: int
    denominator: int
    value: float | None


class ManagerMetrics(DTO):
    manager: str
    application_count: int
    mean_response_minutes: float | None
    conversion: Ratio
    returns: Ratio
    mean_sale_tg: MoneyString | None
    mean_application_tg: MoneyString | None
    complaints: Ratio
    discounts: Ratio
    evidence: dict[str, MetricEvidence] = Field(default_factory=dict)
    source_manager_values: list[str] = Field(default_factory=list)


class Buyer(DTO):
    name: str
    city: str
    category: str
    url: str
    why: str
    source_url: str
    score: int = Field(ge=0, le=100)
    buyer_id: str | None = None


class CardsRequest(DatasetRequest):
    plan_id: str
    plan_revision: int
    buyer_registry_version: str
    factor: MoneyString = "0.50"


class BuyerApplicationEvidence(DTO):
    """C1-reviewed public activity plus explicit application/size assumptions."""
    application: Literal["furniture_insert", "mirror_interior", "display_insert", "partition_panel", "finished_panel"]
    material_ids: list[Identifier] = Field(min_length=1)
    min_dimensions: Dimensions
    max_dimensions: Dimensions | None = None
    requires_cutting: bool
    dimensions_basis: str = Field(min_length=1, max_length=1000)
    activity: str = Field(min_length=1, max_length=2000)
    source_url: str = Field(min_length=1)
    checked_at: str


class BuyerMatch(DTO):
    buyer_id: str
    name: str
    registry_version: str
    remnant_id: str
    remnant_version: int
    material_id: str
    dimensions: Dimensions
    application: str
    activity: str
    source_url: str
    checked_at: str
    dimensions_basis: str
    constraints: list[str]
    explanation: str
    interest_confirmed: Literal[False] = False
    policy_version: Literal["evidence-v1"] = "evidence-v1"


class SaleCard(DTO):
    remnant_id: str
    title: str
    price_tg: MoneyString
    description: str
    target_buyer: str
    top3_buyers: list[str] = Field(min_length=3, max_length=3)
    card_id: str | None = None
    dataset_id: str | None = None
    plan_id: str | None = None
    plan_revision: int | None = None
    remnant_version: int | None = None
    buyer_registry_version: str | None = None
    version: int = 0
    status: Literal["draft", "ready", "stale"] = "draft"
    factor: MoneyString = "0.50"
    top3_buyer_ids: list[str] = Field(default_factory=list)
    assumptions: str = "Коэффициент - проектное допущение, не рыночная оценка и не факт продажи"
    buyer_matches: list[BuyerMatch] = Field(default_factory=list)
    matching_policy: str = "legacy-unexplained"
    match_snapshot_hash: str | None = None


class CardUpdate(DatasetRequest):
    expected_version: int = Field(ge=0, strict=True)
    factor: MoneyString | None = None
    top3_buyer_ids: list[str] | None = Field(default=None, min_length=3, max_length=3)


class SaleCardExportRef(DTO):
    card_id: Identifier
    expected_version: int = Field(ge=0, strict=True)


class SaleCardsExportRequest(DatasetRequest):
    cards: list[SaleCardExportRef] = Field(min_length=5, max_length=5)

    @field_validator('cards')
    @classmethod
    def unique_cards(cls, cards):
        if len({card.card_id for card in cards}) != 5:
            raise ValueError('Выберите пять разных карточек.')
        return cards
