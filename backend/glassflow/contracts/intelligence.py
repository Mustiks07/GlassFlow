"""Catalog, pricing, assistant and dialog-quality DTOs (owner: Claude 3).

Money is always a decimal string; geometry is integer millimetres. Unknown values are null,
never zero. All fields added after the foundation snapshot are optional/defaulted, so the
foundation request shapes remain valid.
"""

from typing import Literal

from pydantic import Field, model_validator

from .common import DTO, DatasetRequest, Dimensions, Evidence, Identifier, MoneyString
from .cutting import DecisionScenario

MappingStatus = Literal["confirmed", "proposed", "ambiguous", "unmapped"]


class CatalogPrice(DTO):
    price_type: Literal["per_m2", "per_sheet", "retail_unit", "bulk_unit", "per_m"]
    amount_tg: MoneyString | None
    minimum_quantity: int | None = None
    unit: str | None = None
    source_field: str | None = None


class MaterialMapping(DTO):
    """Explicit catalog product → warehouse material relation. Never inferred silently."""

    dataset_id: Identifier
    catalog_product_id: Identifier
    material_id: str | None
    status: MappingStatus
    basis: str
    candidate_material_ids: list[str] = Field(default_factory=list)
    confirmed_by: str | None = None
    version: int = 0
    kb_version: str
    materials_version: str | None = None
    evidence: list[Evidence] = Field(default_factory=list)


class CatalogProduct(DTO):
    catalog_product_id: Identifier
    name: str
    category: str
    prices: list[CatalogPrice]
    evidence: list[Evidence]
    kind: str | None = None
    attributes: dict[str, str] = Field(default_factory=dict)
    unknown_fields: dict[str, str] = Field(default_factory=dict)
    kb_version: str | None = None
    mapping: MaterialMapping | None = None


class CatalogRule(DTO):
    rule_id: str
    text: str
    topics: list[str]
    kb_version: str


class CatalogSearchResult(DTO):
    query: str
    status: Literal["exact", "best", "ambiguous", "not_found"]
    candidates: list[CatalogProduct]
    clarification: str | None = None
    kb_version: str


class CatalogIdentityResult(DTO):
    identifier: str
    normalized_identifier: str
    status: Literal["present_priced", "present_price_unknown", "absent", "unresolved", "conflict"]
    absence_basis: Literal["explicit_rule", "exhaustive_code_index"] | None = None
    kb_version: str
    kb_sha256: str
    catalog_index_sha256: str
    checked_product_count: int
    matched_product_ids: list[str]
    rule_ids: list[str]
    known_price_types: list[str] = Field(default_factory=list)
    missing_price_types: list[str] = Field(default_factory=list)
    evidence_scope: Literal["current_kb_snapshot"] = "current_kb_snapshot"
    lookup_version: Literal["catalog-identity-v1"] = "catalog-identity-v1"
    opaque_mention_product_ids: list[str] = Field(default_factory=list)
    opaque_rule_ids: list[str] = Field(default_factory=list)
    message_ru: str
    evidence: list[Evidence]


class PriceVersion(DTO):
    kb_version: str
    sha256: str
    source: str
    product_count: int
    current: bool


class MappingConfirmRequest(DatasetRequest):
    material_id: str | None
    status: Literal["confirmed", "unmapped"] = "confirmed"
    expected_version: int = Field(ge=0)
    confirmed_by: str = Field(min_length=1, max_length=128)
    basis: str = Field(default="manager_confirmation", max_length=500)


class Processing(DTO):
    unpriced_services: list[str] = Field(default_factory=list)
    kind: Literal["none", "euro_edge", "facet", "sandblast"] = "none"
    sides: Literal["all", "selected"] = "all"
    selected_sides: list[Literal["left", "right", "top", "bottom"]] = Field(default_factory=list)


class QuoteRequest(DatasetRequest):
    catalog_product_id: Identifier
    dimensions: Dimensions | None = None
    quantity: int | None = Field(default=1, gt=0, strict=True)
    processing: Processing = Field(default_factory=Processing)
    kb_version: str
    customer_id: str | None = None
    price_basis: Literal["auto", "per_m2", "per_sheet", "unit"] = "auto"
    inventory_mode: Literal["none", "free_whole_remnants", "replan"] = "none"
    premium: bool = False
    assumptions: list[str] = Field(default_factory=list, max_length=20)


class QuoteLine(DTO):
    label: str
    amount_tg: MoneyString
    evidence: list[Evidence]
    component: Literal["glass", "sheet", "edge", "hardware"] | None = None
    quantity: int | None = None
    unit_price_tg: MoneyString | None = None
    unit: str | None = None
    measure_per_unit: str | None = None
    exact_amount_tg: str | None = None
    formula: str | None = None


class UnknownComponent(DTO):
    component: str
    reason_code: str
    message_ru: str
    evidence: list[Evidence] = Field(default_factory=list)


class RemnantCandidateRef(DTO):
    remnant_id: str
    remnant_version: int
    x_mm: int
    y_mm: int
    rot: Literal[0, 1]
    location_raw: str


class QuoteLineDiff(DTO):
    component: str
    before_tg: MoneyString | None
    after_tg: MoneyString | None


class QuoteDiff(DTO):
    from_revision: int
    to_revision: int
    changed_fields: list[str]
    lines: list[QuoteLineDiff]
    total_before_tg: MoneyString | None
    total_after_tg: MoneyString | None


class Quote(DatasetRequest):
    origin: Literal["explicit_request", "assistant_deterministic", "assistant_model"] = "explicit_request"
    origin_conversation_id: str | None = None
    origin_turn_index: int | None = None
    quote_id: Identifier
    revision: int
    status: Literal["calculated", "needs_review", "ready", "confirmed", "superseded", "cancelled"]
    components: list[QuoteLine]
    total_tg: MoneyString | None
    preliminary: bool = True
    clarification: str | None = None
    material_mapping_status: MappingStatus
    material_id: str | None = None
    catalog_product_id: str | None = None
    product_name: str | None = None
    kb_version: str | None = None
    customer_id: str | None = None
    dimensions: Dimensions | None = None
    quantity: int | None = None
    processing: Processing | None = None
    price_basis: str | None = None
    confirmed_parameters: dict[str, str] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    unknown_components: list[UnknownComponent] = Field(default_factory=list)
    known_subtotal_tg: MoneyString | None = None
    rounding_policy: str = "ROUND_HALF_UP to 0.01 per line; total equals the sum of displayed lines"
    source_versions: dict[str, str] = Field(default_factory=dict)
    inventory_status: Literal[
        "not_requested", "checked", "mapping_required", "unavailable", "service_unavailable"
    ] = "not_requested"
    candidate_refs: list[RemnantCandidateRef] = Field(default_factory=list)
    inventory_reason_codes: list[str] = Field(default_factory=list)
    stale: bool = False
    created_at: str | None = None
    confirmed_at: str | None = None
    confirmed_by: str | None = None
    diff: QuoteDiff | None = None
    evidence: list[Evidence] = Field(default_factory=list)


class QuoteChanges(DTO):
    catalog_product_id: str | None = None
    dimensions: Dimensions | None = None
    quantity: int | None = Field(default=None, gt=0, strict=True)
    processing: Processing | None = None
    price_basis: Literal["auto", "per_m2", "per_sheet", "unit"] | None = None
    customer_id: str | None = None
    kb_version: str | None = None


class QuoteReviseRequest(DatasetRequest):
    expected_revision: int = Field(ge=1)
    changes: QuoteChanges = Field(default_factory=QuoteChanges)
    reprice_current_kb: bool = False


class QuoteConfirmRequest(DatasetRequest):
    expected_revision: int = Field(ge=1)
    confirmed_by: str = Field(min_length=1, max_length=128)


class QuoteCancelRequest(DatasetRequest):
    expected_revision: int = Field(ge=1)
    reason: str = Field(default="", max_length=500)


class DimensionNormalizeRequest(DTO):
    text: str = Field(min_length=1, max_length=200)


class DimensionNormalizeResult(DTO):
    status: Literal["ok", "ambiguous", "invalid"]
    dimensions: Dimensions | None = None
    source_text: str
    source_unit: Literal["mm", "cm", "m", "mixed"] | None = None
    normalized_text: str | None = None
    message_ru: str | None = None


class AssistantTurn(DatasetRequest):
    text: str = Field(min_length=1, max_length=16000)
    conversation_id: str | None = None
    customer_id: str | None = None
    kb_version: str
    inventory_mode: Literal["none", "free_whole_remnants", "replan"] = "free_whole_remnants"
    allow_ai: bool = True
    execution_mode: Literal["hybrid", "model_first"] = "hybrid"
    expected_conversation_version: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def consistent_execution_mode(self):
        if self.execution_mode == "model_first" and not self.allow_ai:
            raise ValueError("model_first requires allow_ai=true")
        return self


class ModelAttempt(DTO):
    provider: str
    model_id: str
    status: Literal["ok", "error", "rejected"]
    error_kind: str | None = None


class ToolCallRecord(DTO):
    tool: str
    status: Literal["ok", "rejected", "error", "unavailable"]
    arguments: dict[str, object] = Field(default_factory=dict)
    summary: str = ""
    error_code: str | None = None


class VerifiedFact(DTO):
    fact_id: str
    kind: str
    value: str
    unit: str | None = None
    source_ref: str
    status: Literal["supported", "unsupported", "unknown"] = "supported"


class WorkingCard(DTO):
    intent: str
    catalog_product_id: str | None = None
    product_name: str | None = None
    confirmed_parameters: dict[str, str] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    missing_parameters: list[str] = Field(default_factory=list)
    normalized_dimensions: str | None = None
    facts: list[VerifiedFact] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)
    needs_manager: bool = False


class ClarificationOption(DTO):
    choice_id: str
    label: str
    kind: Literal["product", "unit", "sides", "price_basis"]
    reply_text: str


class AssistantChoice(DatasetRequest):
    conversation_id: str
    kb_version: str
    turn_index: int = Field(ge=0)
    choice_id: str


class AssistantReply(DTO):
    conversation_id: str
    answer: str
    clarification: str | None = None
    clarification_options: list[ClarificationOption] = Field(default_factory=list)
    quote: Quote | None = None
    evidence: list[Evidence]
    mode: Literal["online", "local_limited"]
    provider: str | None = None
    model_id: str | None = None
    answer_path: Literal["deterministic", "llm_tools", "fallback"] = "deterministic"
    status: Literal["answered", "clarification", "manager_handoff", "limited"] = "answered"
    card: WorkingCard | None = None
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    verifier_status: Literal["supported", "unsupported_replaced", "not_applicable"] = "supported"
    ai_unavailable_reason: str | None = None
    turn_index: int = 0
    latency_ms: int | None = None
    execution_mode: Literal["hybrid", "model_first"] = "hybrid"
    origin: Literal["model", "deterministic", "cache", "fallback", "reuse"] = "deterministic"
    cache_hit: bool = False
    model_call_count: int = 0
    model_attempts: list[ModelAttempt] = Field(default_factory=list)
    selected_provider: str | None = None
    selected_model_id: str | None = None
    verifier_reject_count: int = 0
    verifier_repair_count: int = 0


class ConversationTurnView(DTO):
    turn_index: int
    user_text: str
    reply: AssistantReply
    created_at: str


class Conversation(DTO):
    conversation_id: str
    dataset_id: str
    customer_id: str | None
    context: dict[str, str]
    turns: list[ConversationTurnView]


class IntentLine(DTO):
    line_id: Identifier
    text: str = Field(min_length=1, max_length=4000)
    request: QuoteRequest | None = None
    clarification: str | None = None
    quote: Quote | None = None


class IntentReminder(DTO):
    source_app_ids: list[Identifier] = Field(min_length=1, max_length=25)
    owner: Identifier


class IntentPlanCreate(DatasetRequest):
    customer_ref: Identifier
    operator: Identifier
    request_text: str = Field(min_length=1, max_length=16000)
    goal: Literal["prepare_offer", "reserve", "handover"] = "prepare_offer"
    lines: list[IntentLine] | None = Field(default=None, max_length=100)
    reminder: IntentReminder | None = None
    compare_variants: bool = False
    comparison_budget_seconds: int = Field(default=5, ge=1, le=30, strict=True)
    area_concession_mm2: int = Field(default=0, ge=0, strict=True)
    proposal_ref: Identifier | None = None


class IntentPlanAction(DatasetRequest):
    expected_version: int = Field(ge=0, strict=True)
    operator: Identifier
    customer_ref: Identifier


class IntentLineUpdate(IntentPlanAction):
    request: QuoteRequest
    text: str = Field(min_length=1, max_length=4000)


class IntentStep(DTO):
    step_id: str
    operation: Literal["clarify", "calculate", "create_basket", "joint_selection", "compare_variants", "choose_variant", "bind", "confirm", "reserve", "warehouse_check", "handover", "draft_reminder"]
    label_ru: str
    depends_on: list[str] = Field(default_factory=list)
    status: Literal["pending", "ready", "waiting", "blocked", "completed", "error"] = "pending"
    requires_confirmation: bool = True
    expected_effect_ru: str
    result: dict[str, object] = Field(default_factory=dict)
    error_code: str | None = None


class IntentStepConfirm(IntentPlanAction):
    step_id: str
    human_confirmed: bool = Field(strict=True)
    expected_basket_version: int | None = Field(default=None, ge=0, strict=True)
    note: str = Field(default="", max_length=2000)
    retry_failed: bool = Field(default=False, strict=True)
    candidate_id: Identifier | None = None
    expected_scenario_version: int | None = Field(default=None, ge=0, strict=True)
    expected_remnant_versions: dict[str, int] = Field(default_factory=dict)


class IntentPlan(IntentPlanCreate):
    plan_id: str
    version: int = Field(ge=0)
    state: Literal["needs_clarification", "preview", "running", "blocked", "completed", "stale"]
    kb_version: str
    lines: list[IntentLine]
    steps: list[IntentStep]
    missing_facts: list[str]
    fact_versions: dict[str, str]
    basket_id: str | None = None
    basket_version: int | None = None
    total_tg: str | None = None
    known_subtotal_tg: str | None = None
    created_at: str
    updated_at: str
    origin: Literal["deterministic_typed_plan", "model_assisted_typed_plan"] = "deterministic_typed_plan"
    model_call_count: Literal[0] = 0
    decision_scenario: DecisionScenario | None = None
    proposal_origin: Literal["model", "deterministic", "fallback"] | None = None
    proposal_model_call_count: int = Field(default=0, ge=0)
    notice_ru: str = "План и черновики не подтверждают наличие, резерв, физический расход или продажу. Каждый эффект применяется отдельно после проверки и подтверждения."


class IntentProposalRequest(DatasetRequest):
    customer_ref: Identifier
    operator: Identifier
    request_text: str = Field(min_length=1, max_length=16000)
    requested_goal: Literal["prepare_offer", "reserve", "handover"] | None = None
    compare_variants: bool | None = None
    allow_ai: bool = False


class IntentProposalDraft(DTO):
    goal: Literal["prepare_offer", "reserve", "handover"]
    compare_variants: bool
    line_refs: list[Identifier] = Field(min_length=1, max_length=100)
    missing_line_ids: list[Identifier] = Field(default_factory=list, max_length=100)
    steps: list[Literal["calculate", "create_basket", "joint_selection", "compare_variants", "choose_variant", "bind", "confirm", "reserve", "warehouse_check", "handover"]] = Field(min_length=1, max_length=12)


class IntentProposal(DatasetRequest):
    proposal_id: Identifier
    customer_ref: Identifier
    operator: Identifier
    request_text: str
    kb_version: str
    lines: list[IntentLine]
    draft: IntentProposalDraft
    input_hash: str
    prompt_version: Literal["intent-proposal-v1"] = "intent-proposal-v1"
    origin: Literal["model", "deterministic", "fallback"]
    model_call_count: int = Field(ge=0)
    provider: str | None = None
    model_id: str | None = None
    rejection_code: str | None = None
    created_at: str
    notice_ru: str = "Модель предлагает только разрешённую структуру. Цены, геометрия, права и каждое действие проверяются приложением; резерв и расход не выполнены."


ReviewCategory = Literal["correct_policy", "missing_parameter", "kb_fact", "provider_error", "verifier_reject"]


class IntelligenceReviewItem(DatasetRequest):
    item_id: str
    kb_version: str
    category: ReviewCategory
    reason_codes: list[str]
    status: Literal["open", "resolved"] = "open"
    version: int = 1
    user_text: str
    conversation_id: str | None = None
    turn_index: int | None = None
    occurrences: int = 1
    created_at: str
    updated_at: str
    resolved_by: str | None = None
    resolution_note: str | None = None


class ReviewResolveRequest(DatasetRequest):
    expected_version: int = Field(ge=1)
    resolved_by: str = Field(min_length=1, max_length=128)
    resolution_note: str = Field(min_length=1, max_length=2000)


class KnowledgeImpactRequest(DatasetRequest):
    expected_kb_version: str
    proposed_content: str = Field(min_length=2, max_length=5_000_000)


class KnowledgeImpactPreview(DatasetRequest):
    item_id: str
    current_kb_version: str
    expected_platform_version: int
    proposed_kb_version: str
    proposed_sha256: str
    changed_products: list[str]
    changed_rules: list[str]
    affected_quotes: list[str]
    mapping_changes: list[str]
    no_op: bool
    apply_method: Literal["POST"] = "POST"
    apply_path: str
    requires_explicit_human_confirmation: bool = True
    warnings: list[str] = Field(default_factory=list)


class ManagerCorrectionRequest(DatasetRequest):
    id: str = Field(min_length=1, max_length=128)
    client: str = Field(max_length=16000)
    manager: str = Field(max_length=16000)
    kb_version: str


class ManagerCorrectionDraft(DatasetRequest):
    draft_id: str
    dialog_id: str
    input_sha256: str
    kb_version: str
    status: Literal["DRAFT_VERIFIED", "NEEDS_REVIEW", "NOT_NEEDED"]
    answer: str | None = None
    catalog_product_id: str | None = None
    applicable_price_tg: MoneyString | None = None
    price_meaning: str | None = None
    unit: str | None = None
    source_ref: str | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    reason_code: str
    created_at: str
    requires_human_review: bool = True
    is_current: bool = True
    current_kb_version: str | None = None


class DialogRequest(DatasetRequest):
    id: str
    client: str
    manager: str
    kb_version: str


class PriceMention(DTO):
    raw: str
    amount_tg: MoneyString
    meaning: Literal["per_m2", "per_sheet", "retail_unit", "bulk_unit", "total", "unspecified"]


class DialogVerdict(DTO):
    id: str
    verdict: Literal["OK", "ERROR", "NEEDS_REVIEW"]
    correct: MoneyString | None = None
    evidence: list[Evidence]
    catalog_product_id: str | None = None
    reference_tg: MoneyString | None = None
    reference_meaning: str | None = None
    mentions: list[PriceMention] = Field(default_factory=list)
    reason_code: str | None = None
    explanation_ru: str | None = None
    input_sha256: str | None = None


class DialogRow(DTO):
    id: str = Field(min_length=1, max_length=128)
    client: str = Field(max_length=16000)
    manager: str = Field(max_length=16000)


class DialogBatchRequest(DatasetRequest):
    kb_version: str
    dialogs: list[DialogRow] = Field(min_length=1, max_length=1000)


class DialogBatchResult(DTO):
    dataset_id: str
    kb_version: str
    verdicts: list[DialogVerdict]
    complete: bool
    counts: dict[str, int]
    export_blockers: list[str]


class QuestionRow(DTO):
    id: str = Field(min_length=1, max_length=128)
    question: str = Field(max_length=16000)


class AnswerBatchRequest(DatasetRequest):
    kb_version: str
    questions: list[QuestionRow] = Field(min_length=1, max_length=1000)
    allow_ai: bool = True


class AnswerRow(DTO):
    clarification: str | None = None
    id: str
    answer: str
    status: Literal["answered", "clarification", "manager_handoff", "limited", "failed"]
    answer_path: str
    provider: str | None = None
    model_id: str | None = None
    input_sha256: str
    evidence: list[Evidence] = Field(default_factory=list)


class AnswerBatchResult(DTO):
    dataset_id: str
    kb_version: str
    answers: list[AnswerRow]
    complete: bool
    counts: dict[str, int]
    export_blockers: list[str]


class AIProfileView(DTO):
    profile: str
    provider: Literal["gemini", "openrouter", "judge_gateway", "basisweb", "none"]
    model_id: str | None
    mode: Literal["free_only", "paid_enabled"]
    fallback_models: list[str] = Field(default_factory=list)
    key_configured: bool
    budget_limit_usd: MoneyString = "0"
    included_quota_enabled: bool = False
    quota_token_budget: int = 1_000_000
    quota_tokens_spent: int = 0
    request_timeout_s: float | None = None
    turn_deadline_s: float | None = None
    limits: dict[str, int | None] = Field(default_factory=dict)


class AICheckRequest(DTO):
    profile: str = Field(default="default", max_length=64)
    live: bool = False


class AICheckResult(DTO):
    profile: str
    status: Literal["available", "no_key", "access_denied", "rate_limited", "unavailable", "invalid_profile"]
    provider: str
    model_id: str | None
    capabilities: dict[str, bool] = Field(default_factory=dict)
    quota: dict[str, int | None] = Field(default_factory=dict)
    message_ru: str
    live_checked: bool
    latency_ms: int | None = None
