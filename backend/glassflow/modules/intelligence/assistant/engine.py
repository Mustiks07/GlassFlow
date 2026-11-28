"""Turn orchestration: deterministic facts first, online AI only where it adds understanding.

1. The local engine analyses the request. Recognized, unambiguous requests are answered from
   Pricing/KB facts (``deterministic``) — fast, reproducible and quota-free.
2. If the request is not recognized (or the product was not found) and an AI profile is
   available, the tool-calling model runs (``llm_tools``); its text is shown only after
   verify_answer accepts it.
3. Provider errors, iteration caps and unsupported claims fall back to the deterministic
   answer or a concrete clarification (``fallback``); the reply states the limited mode.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from collections import OrderedDict
from dataclasses import dataclass, field

from ..catalog.identity import identities_in_text
from ..catalog.kb import KnowledgeBase
from ..catalog.mapping import MappingDecision
from ..catalog.matching import UNSUPPORTED_IDENTIFIERS
from ..catalog.text import normalize
from ..ports_consumed import CrmPort, InventoryPort, ScenarioPort
from ..providers.base import ProviderError
from ..providers.policy import capture_attempts
from ..providers.settings import AIRuntime
from .llm import LlmOutcome, run_llm_turn
from .local import MAX_SENTENCES, LocalEngine, LocalOutcome, TurnContext
from .prompts import PROMPT_VERSION
from .tools import ASSISTANT_TOOLSET, ToolContext, remember_identity

ENGINE_VERSION = "dialog-engine-v7-order-semantics"


class AnswerCache:
    """Per-service LRU cache of verified AI answers. Inventory-dependent answers are never cached."""

    def __init__(self, capacity: int = 512):
        self.capacity = capacity
        self._data: OrderedDict[str, dict] = OrderedDict()

    def get(self, key: str) -> dict | None:
        value = self._data.get(key)
        if value is not None:
            self._data.move_to_end(key)
        return value

    def put(self, key: str, value: dict) -> None:
        self._data[key] = value
        self._data.move_to_end(key)
        while len(self._data) > self.capacity:
            self._data.popitem(last=False)


def cache_key(text: str, kb_version: str, model_chain: list[str], context: dict[str, str]) -> str:
    """Content-based key: normalized text + KB/prompt/model/engine versions + meaningful context.

    The question/app ID is deliberately not part of the key.
    """
    meaningful = {k: v for k, v in sorted(context.items()) if k not in {"customer_id"}}
    payload = json.dumps(
        {
            "text": normalize(text),
            "kb": kb_version,
            "prompt": PROMPT_VERSION,
            "engine": ENGINE_VERSION,
            "models": model_chain,
            "context": meaningful,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass
class TurnResult:
    answer: str
    clarification: str | None
    status: str
    answer_path: str
    mode: str
    provider: str | None
    model_id: str | None
    verifier_status: str
    local: LocalOutcome
    llm: LlmOutcome | None
    ai_unavailable_reason: str | None
    latency_ms: int
    cache_hit: bool = False
    tool_records: list[dict] = field(default_factory=list)
    tool_context: ToolContext | None = None
    model_attempts: list[dict] = field(default_factory=list)


def _limit_sentences(text: str) -> str:
    parts = [p for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p]
    return " ".join(parts[:MAX_SENTENCES])


class AssistantEngine:
    def __init__(
        self,
        kb: KnowledgeBase,
        mappings: dict[str, MappingDecision],
        *,
        dataset_id: str,
        runtime: AIRuntime | None = None,
        inventory: InventoryPort | None = None,
        crm: CrmPort | None = None,
        scenario: ScenarioPort | None = None,
        cache: AnswerCache | None = None,
    ):
        self.kb = kb
        self.mappings = mappings
        self.dataset_id = dataset_id
        self.runtime = runtime
        self.inventory = inventory
        self.crm = crm
        self.scenario = scenario
        self.cache = cache if cache is not None else AnswerCache()
        self.local = LocalEngine(kb, mappings, dataset_id=dataset_id, inventory=inventory)

    def _needs_ai(self, local: LocalOutcome) -> bool:
        if any(f.kind == "catalog_absent" for f in local.facts.facts):
            return False  # Exact current-KB absence is already a complete, scoped domain fact.
        if not local.recognized or local.status == "limited":
            return True
        return any(f.value == "product_not_in_kb" for f in local.facts.facts)

    async def turn(
        self,
        text: str,
        context: TurnContext | None = None,
        *,
        inventory_mode: str = "none",
        allow_ai: bool = True,
        correlation_id: str | None = None,
        strategy: str = "hybrid",
    ) -> TurnResult:
        """strategy: ``hybrid`` (default; AI only for unrecognized requests) or ``ai_first``
        (evaluation of the online path: the model answers every turn, deterministic fallback)."""
        started = time.monotonic()
        local = self.local.respond(text, context, inventory_mode=inventory_mode)
        identities = identities_in_text(self.kb, text)
        conflicts = [identity for identity in identities if identity.status == "conflict"]
        if conflicts:
            local.intent, local.status, local.needs_manager = "catalog_identity_conflict", "manager_handoff", True
            local.pricing, local.recognized = None, True
            local.context.product_id = None
            local.sentences = [identity.message_ru for identity in conflicts]
            local.missing_parameters = []
        runtime = self.runtime
        ai_ready = bool(runtime and runtime.available and allow_ai)
        reason = None if ai_ready else (runtime.reason_ru if runtime and runtime.reason_ru else "AI-профиль не настроен.")
        if not allow_ai:
            reason = "AI отключен для этого запроса."
        mode = "online" if ai_ready else "local_limited"
        base = dict(local=local, ai_unavailable_reason=reason)

        def deterministic(path: str = "deterministic", verifier: str = "supported", llm=None, mode_value=mode, why=reason):
            return TurnResult(
                answer=local.answer,
                clarification=local.clarification,
                status=local.status,
                answer_path=path,
                mode=mode_value,
                provider=None,
                model_id=None,
                verifier_status=verifier,
                llm=llm,
                latency_ms=int((time.monotonic() - started) * 1000),
                local=local,
                ai_unavailable_reason=why,
                model_attempts=llm.model_attempts if llm else [],
            )

        if local.intent == "basket_quote":
            return deterministic()
        if local.missing_parameters and any(p in local.missing_parameters for p in ("quantity", "dimensions_invalid")):
            return deterministic()
        if not ai_ready and strategy == "ai_first":
            return deterministic("fallback", "not_applicable", mode_value="local_limited")
        if not ai_ready or (strategy != "ai_first" and not self._needs_ai(local)):
            return deterministic()

        assert runtime is not None and runtime.client is not None
        chain = runtime.client.chain()
        key = cache_key(text, self.kb.version, chain, (context or TurnContext()).to_dict())
        cached = self.cache.get(key) if strategy != "ai_first" else None
        if cached is not None:
            return TurnResult(
                answer=cached["answer"], clarification=cached.get("clarification"), status=cached["status"],
                answer_path="llm_tools", mode="online", provider=cached.get("provider"), model_id=cached.get("model_id"),
                verifier_status="supported", llm=None, latency_ms=int((time.monotonic() - started) * 1000),
                cache_hit=True, **base,
            )
        ctx = ToolContext(
            self.kb, self.mappings, self.dataset_id, self.inventory, self.crm, self.scenario, user_text=text
        )
        ctx.unpriced_services = local.context.unpriced_services
        if local.needs_manager and local.pricing and local.pricing.missing_service_rates_only:
            ctx.expected_partial_quote = local.pricing
        ctx.required_quote = bool(local.intent == "quote" and local.pricing is not None and local.pricing.lines)
        for identity in identities:
            remember_identity(ctx, identity, required=True)
        deadline = started + runtime.profile.turn_deadline_s
        tool_names = [name for name in ASSISTANT_TOOLSET if not (name == "find_remnants" and inventory_mode == "none")]
        attempts: list[dict] = []
        with capture_attempts(attempts):
            try:
                async with asyncio.timeout(max(0, deadline - time.monotonic())):
                    llm = await run_llm_turn(
                        runtime.client, ctx, text, local.context.to_dict(), deadline=deadline,
                        correlation_id=correlation_id, tool_names=tool_names,
                    )
            except TimeoutError:
                llm = LlmOutcome(status="provider_error", error=ProviderError("timeout", "Истек общий срок ответа AI."))
        llm.model_attempts = attempts
        llm.model_calls = len(attempts)
        if time.monotonic() > deadline and llm.status != "provider_error":
            llm.status = "provider_error"
            llm.error = ProviderError("timeout", "Истек общий срок ответа AI.")
        if llm.status == "provider_error":
            why = llm.error.args[0] if llm.error else "AI недоступен."
            return deterministic("fallback", "not_applicable", llm, "local_limited", why)
        if llm.status != "final" or not llm.answer:
            verifier = "unsupported_replaced" if llm.status == "verifier_rejected" else "not_applicable"
            why = ("Ответ AI не прошел предметную проверку фактов; показан проверенный локальный ответ."
                   if llm.status == "verifier_rejected" else
                   "AI не завершил ответ за разрешенное число шагов; показан проверенный локальный ответ.")
            return deterministic("fallback", verifier, llm, why=why)
        if local.catalog_match_reason in UNSUPPORTED_IDENTIFIERS and (
            ctx.last_quote is not None or any(f"[[{key}]]" in llm.answer or claim in llm.answer
                                              for key, claim in ctx.facts.commercial_claims.items()
                                              if key not in ctx.identity_reference_keys)
        ):
            llm.status = "verifier_rejected"
            return deterministic("fallback", "unsupported_replaced", llm,
                                 why="AI подменил неизвестный артикул или марку каталожным товаром; требуется уточнение.")
        if ctx.last_quote is not None and any(identity.status == "conflict" or (
                identity.status == "present_price_unknown" and not identity.matched_product_ids)
                for identity in ctx.catalog_identities.values()):
            llm.status = "verifier_rejected"
            return deterministic("fallback", "unsupported_replaced", llm,
                why="Цена другой позиции не заменяет неизвестную или противоречивую цену указанной модели.")
        if local.pricing is not None and ctx.last_quote is not None:
            expected = local.pricing.confirmed_parameters
            actual = ctx.last_quote.confirmed_parameters
            bound_fields = ("catalog_product_id", "length_mm", "width_mm", "quantity", "price_basis", "processing", "edge_sides")
            if (any(expected.get(k) != actual.get(k) for k in bound_fields)
                    or ctx.last_quote.total != local.pricing.total):
                llm.status = "verifier_rejected"
                return deterministic("fallback", "unsupported_replaced", llm,
                                     why="Параметры расчета AI отличаются от подтвержденных параметров запроса; показан проверенный локальный расчет.")
        if ctx.unpriced_services and (not llm.needs_manager or not ctx.last_quote
                                     or not all(label in llm.answer.casefold() for label in ctx.unpriced_services)):
            llm.status = "verifier_rejected"
            return deterministic("fallback", "unsupported_replaced", llm,
                                 why="В ответе не учтена услуга без подтвержденной цены.")
        if ctx.required_quote and (ctx.last_quote is None or (
                llm.clarification and not local.missing_parameters and not local.needs_manager)):
            llm.status = "verifier_rejected"
            return deterministic("fallback", "unsupported_replaced", llm,
                why="AI не завершил проверенный расчёт или повторно запросил известные параметры; показан полный локальный результат.")
        manager_priced = (local.intent == "mirror_model" or
                          (local.missing_parameters and set(local.missing_parameters) <= {"per_m2_price", "processing_price"}))
        if local.needs_manager and manager_priced and llm.clarification:
            llm.status = "verifier_rejected"
            return deterministic("fallback", "unsupported_replaced", llm,
                                 why="AI запросил параметры, которые не устраняют отсутствие ставки; вопрос передан менеджеру.")
        # Model tools cannot turn a user's unresolved product/processing choice
        # into a final offer. The same mandatory-domain gate applies in both modes.
        if local.status == "clarification" and local.missing_parameters and (
            not llm.clarification or ctx.last_quote is not None
        ):
            llm.status = "verifier_rejected"
            return deterministic("fallback", "unsupported_replaced", llm,
                                 why="AI не разрешил обязательное уточнение; показан проверенный локальный ответ.")
        if (llm.needs_manager and inventory_mode == "none" and local.intent == "quote"
            and local.status == "answered" and not local.needs_manager and not local.missing_parameters
            and ctx.last_quote is not None and ctx.last_quote.total is not None and not ctx.last_quote.unknowns):
            llm.status = "verifier_rejected"
            return deterministic("fallback", "unsupported_replaced", llm,
                                 why="AI пометил полный известный расчет как неразрешенный вопрос менеджеру; показан проверенный локальный ответ.")
        answer = _limit_sentences(llm.answer)
        status = "manager_handoff" if llm.needs_manager else ("clarification" if llm.clarification else "answered")
        result = TurnResult(
            answer=answer,
            clarification=llm.clarification,
            status=status,
            answer_path="llm_tools",
            mode="online",
            provider=llm.provider,
            model_id=llm.model_id,
            verifier_status="supported",
            llm=llm,
            latency_ms=int((time.monotonic() - started) * 1000),
            tool_context=ctx,
            model_attempts=attempts,
            **base,
        )
        result.ai_unavailable_reason = None
        if not ctx.remnant_checked:
            self.cache.put(
                key,
                {
                    "answer": answer,
                    "clarification": llm.clarification,
                    "status": status,
                    "provider": llm.provider,
                    "model_id": llm.model_id,
                },
            )
        return result
