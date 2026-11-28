"""Versioned declarative workflow; untrusted text never becomes an executable command."""

import base64
from decimal import Decimal

from sqlalchemy import select

from glassflow.contracts.intelligence import IntentLine, IntentPlan, IntentStep
from glassflow.core.errors import AppError
from glassflow.core.models import ObjectRow, now, uid
from glassflow.core.uow import (
    audit,
    canonical_hash,
    get_object,
    idempotency_record,
    idempotent,
    write_transaction,
)


class ParseProgress:
    def progress(self, *args):
        pass


class IntentPlanService:
    def __init__(self, intelligence, factory, commands):
        self.intelligence, self.factory, self.commands = intelligence, factory, commands

    @staticmethod
    def owner(plan, body):
        if (body.customer_ref, body.operator) != (plan.customer_ref, plan.operator):
            raise AppError(409, "INTENT_OWNER_MISMATCH", "Продолжить план может его менеджер для исходного клиента.")

    @staticmethod
    def load(session, dataset_id, plan_id, version=None):
        return IntentPlan.model_validate(get_object(session, dataset_id, "intent_plan", plan_id, version).data)

    def save(self, session, plan, correlation, action):
        from .models import QuoteRevisionRow
        for line in plan.lines:
            if line.quote and not session.scalar(select(QuoteRevisionRow).where(
                    QuoteRevisionRow.dataset_id == plan.dataset_id,
                    QuoteRevisionRow.quote_id == line.quote.quote_id,
                    QuoteRevisionRow.revision == line.quote.revision)):
                self.intelligence._store_revision(session, line.quote, line.request)
        row = session.get(ObjectRow, (plan.dataset_id, "intent_plan", plan.plan_id))
        if row is None:
            row = ObjectRow(dataset_id=plan.dataset_id, kind="intent_plan", id=plan.plan_id, version=0, data={})
            session.add(row)
        else:
            plan.version += 1
        plan.updated_at = now()
        row.version, row.data = plan.version, plan.model_dump(mode="json")
        audit(session, plan.dataset_id, "intent." + action, plan.plan_id, correlation, plan=row.data)
        session.flush()
        return row.data

    def parse(self, body):
        from .baskets import parse_basket
        document = self.intelligence.sources.knowledge_base(body.dataset_id)
        version = self.intelligence.catalog_for(body.dataset_id).kb.version
        if body.lines is not None:
            if not body.lines:
                raise AppError(422, "INTENT_LINES_EMPTY", "Добавьте хотя бы одну позицию.")
            return [line.model_copy(update={"quote": None}) for line in body.lines], version
        value = parse_basket({"dataset_id": body.dataset_id, "customer_ref": body.customer_ref,
            "basket_id": "intent-preview", "basket_version": 0, "input_hash": "preview",
            "request_text": body.request_text, "kb_version": version,
            "kb_bytes_b64": base64.b64encode(document.content).decode("ascii")}, ParseProgress())
        return [IntentLine.model_validate(line) for line in value["lines"]], version

    def price(self, plan):
        missing, known = [], []
        if len({line.line_id for line in plan.lines}) != len(plan.lines):
            raise AppError(422, "INTENT_DUPLICATE_LINE", "Идентификаторы позиций должны различаться.")
        for line in plan.lines:
            if line.request is None:
                missing.append(f"{line.line_id}: {line.clarification or 'Уточните параметры позиции.'}")
                continue
            if line.request.dataset_id != plan.dataset_id or line.request.customer_id not in {None, plan.customer_ref}:
                raise AppError(409, "INTENT_LINE_OWNER", "Позиция относится к другому набору или клиенту.")
            if line.request.kb_version != plan.kb_version:
                raise AppError(409, "INTENT_KB_STALE", "Позиция рассчитана по другой версии прайса.")
            line.request = line.request.model_copy(update={"customer_id": plan.customer_ref,
                "kb_version": plan.kb_version, "inventory_mode": "none"})
            if line.quote is None:
                line.quote = self.intelligence.prepare_quote(line.request)
            line.clarification = line.quote.clarification
            if line.quote.known_subtotal_tg is not None:
                known.append(Decimal(line.quote.known_subtotal_tg))
            if (line.quote.total_tg is None or line.quote.status not in {"calculated", "ready", "confirmed"}
                    or line.clarification):
                missing.append(f"{line.line_id}: {line.clarification or 'Проверьте неизвестные параметры.'}")
        plan.missing_facts = missing
        plan.known_subtotal_tg = format(sum(known, Decimal(0)), "f") if known else None
        plan.total_tg = plan.known_subtotal_tg if not missing else None
        plan.state = "needs_clarification" if missing else "preview"
        plan.fact_versions = {"kb": plan.kb_version, **{
            f"quote:{line.line_id}": f"{line.quote.quote_id}:{line.quote.revision}"
            for line in plan.lines if line.quote}}
        return plan

    @staticmethod
    def steps(plan):
        previous = []
        definitions = [("calculate", "Проверить все цены и параметры", "Только проверенные расчёты; без резерва.", False),
            ("create_basket", "Подтвердить цены и создать общую корзину", "Подтверждённые цены и черновик всех позиций для исходного клиента, без резерва.", True),
            ("joint_selection", "Подобрать остатки совместно", "Фоновый проверяемый подбор, без резерва.", True)]
        if plan.compare_variants:
            definitions += [("compare_variants", "Сравнить полные варианты", "Два подхода на одном снимке, без изменения склада.", True),
                            ("choose_variant", "Выбрать полный вариант", "Сохранённый совместный план, ещё без резерва.", True)]
        definitions.append(("bind", "Привязать совместный вариант", "Цены и геометрия одной корзины, без списания.", True))
        if plan.goal in {"reserve", "handover"}:
            definitions += [("confirm", "Подтвердить всю корзину", "Принятое предложение, ещё без резерва.", True),
                            ("reserve", "Зарезервировать материал", "Атомарный резерв всех деталей.", True)]
        if plan.goal == "handover":
            definitions += [("warehouse_check", "Подтвердить личную проверку склада", "Требуется заметка фактической проверки.", True),
                            ("handover", "Передать в работу", "Задание складу, ещё не физический расход.", True)]
        if plan.reminder:
            definitions.append(("draft_reminder", "Подготовить локальное напоминание", "Черновик исходному клиенту; без отправки.", True))
        old = {s.operation: s for s in plan.steps}
        steps = []
        for operation, label, effect, confirmation in definitions:
            step = old.get(operation) or IntentStep(step_id=operation, operation=operation, label_ru=label,
                expected_effect_ru=effect, requires_confirmation=confirmation)
            step.depends_on = list(previous)
            if operation == "calculate":
                step.status = "completed" if not plan.missing_facts else "blocked"
            elif step.status not in {"completed", "waiting", "error"}:
                step.status = "ready" if all(s.status == "completed" for s in steps) else "blocked"
            steps.append(step)
            previous = [step.step_id]
        plan.steps = steps

    def create(self, body, key, correlation):
        # Parse/pricing outside the writer; only draft quotes may be persisted here.
        with self.factory() as session:
            self.commands.workspace(session, body.dataset_id)
            previous = idempotency_record(session, body.dataset_id, "intent.create", key, body.model_dump(mode="json"))
            if previous is not None:
                return previous.result
            proposal = None
            if body.proposal_ref:
                from .intent_proposals import IntentProposalService
                proposal = IntentProposalService.load(session, body.dataset_id, body.proposal_ref)
                self.owner(proposal, body)
                if (proposal.request_text != body.request_text or proposal.draft.goal != body.goal
                        or proposal.draft.compare_variants != body.compare_variants
                        or proposal.kb_version != self.intelligence.catalog_for(body.dataset_id).kb.version):
                    raise AppError(409, "INTENT_PROPOSAL_STALE", "Изменились запрос, цель, клиент или прайс предложения.")
                if body.lines is not None and canonical_hash([line.model_dump(mode="json") for line in body.lines]) != canonical_hash([
                        line.model_dump(mode="json") for line in proposal.lines]):
                    raise AppError(409, "INTENT_PROPOSAL_LINES_CHANGED", "Уточните строки уже созданного плана с его версиями.")
        lines, kb = (proposal.lines, proposal.kb_version) if proposal else self.parse(body)
        plan = IntentPlan(**body.model_dump(exclude={"lines"}), plan_id=uid(), version=0,
            state="needs_clarification", kb_version=kb, lines=lines, steps=[], missing_facts=[],
            fact_versions={}, created_at=now(), updated_at=now())
        if proposal:
            plan.proposal_origin, plan.proposal_model_call_count = proposal.origin, proposal.model_call_count
            if proposal.origin == "model":
                plan.origin = "model_assisted_typed_plan"
        self.price(plan)
        self.steps(plan)
        with write_transaction(self.factory) as session:
            return idempotent(session, body.dataset_id, "intent.create", key, body.model_dump(mode="json"),
                lambda: self.save(session, plan, correlation, "create"))

    def get(self, dataset_id, plan_id):
        with self.factory() as session:
            return self.load(session, dataset_id, plan_id)

    def list(self, dataset_id):
        with self.factory() as session:
            self.commands.workspace(session, dataset_id)
            return [IntentPlan.model_validate(row.data) for row in session.scalars(select(ObjectRow).where(
                ObjectRow.dataset_id == dataset_id, ObjectRow.kind == "intent_plan"))]

    def update_line(self, plan_id, line_id, body, key, correlation):
        plan = self.get(body.dataset_id, plan_id)
        self.owner(plan, body)
        with self.factory() as session:
            previous = idempotency_record(session, body.dataset_id, f"intent.line:{plan_id}:{line_id}", key,
                                          body.model_dump(mode="json"))
            if previous is not None:
                return previous.result
        if plan.version != body.expected_version:
            raise AppError(409, "VERSION_CONFLICT", "План изменился; обновите его.")
        if plan.basket_id:
            raise AppError(409, "INTENT_ALREADY_APPLIED", "Редактируйте созданную корзину с её проверками или создайте новый план.")
        line = next((line for line in plan.lines if line.line_id == line_id), None)
        if line is None:
            raise AppError(404, "INTENT_LINE_NOT_FOUND", "Позиция не найдена.")
        if (body.request.kb_version != self.intelligence.catalog_for(body.dataset_id).kb.version
                or body.request.kb_version != plan.kb_version):
            raise AppError(409, "INTENT_KB_STALE", "Прайс изменился; сначала обновите план.")
        if line.request and "unpriced_services" not in body.request.processing.model_fields_set:
            body.request.processing.unpriced_services = list(line.request.processing.unpriced_services)
        line.request, line.text, line.clarification, line.quote = body.request, body.text, None, None
        plan.kb_version = body.request.kb_version
        self.price(plan)
        plan.steps = []
        self.steps(plan)
        with write_transaction(self.factory) as session:
            def action():
                self.load(session, body.dataset_id, plan_id, body.expected_version)
                return self.save(session, plan, correlation, "clarify")
            return idempotent(session, body.dataset_id, f"intent.line:{plan_id}:{line_id}", key,
                body.model_dump(mode="json"), action)

    def refresh(self, session, plan):
        current = self.intelligence.catalog_for(plan.dataset_id).kb.version
        if current != plan.kb_version:
            plan.state, plan.missing_facts = "stale", ["Прайс изменился. Создайте новый план по актуальным ценам."]
            return
        for line in plan.lines:
            if line.quote:
                fresh = self.intelligence.get_quote(line.quote.quote_id, plan.dataset_id)
                if (fresh.revision != line.quote.revision or fresh.stale
                        or fresh.status not in {"calculated", "ready", "confirmed"}):
                    plan.state, plan.missing_facts = "stale", ["Расчёт позиции изменился; создайте актуальный план."]
                    return
        if plan.basket_id:
            basket = self.commands.load_basket(session, plan.dataset_id, plan.basket_id)
            if basket.customer_ref != plan.customer_ref or canonical_hash([
                    line.request.model_dump(mode="json") if line.request else None for line in basket.lines]) != canonical_hash([
                    line.request.model_dump(mode="json") if line.request else None for line in plan.lines]):
                plan.state, plan.missing_facts = "stale", ["Изменились клиент или состав корзины."]
                return
            plan.basket_version = basket.version
            plan.fact_versions["basket"] = str(basket.version)
            if basket.facts and basket.facts.stock:
                plan.fact_versions.update({f"remnant:{key}": str(version) for key, version in basket.facts.stock.remnant_versions.items()})
            if basket.state in {"stale", "cancelled"}:
                plan.state, plan.missing_facts = "stale", ["Корзина устарела или отменена; требуется восстановление."]
                return
        from glassflow.core.jobs import get_job
        for step in plan.steps:
            if step.operation in {"joint_selection", "compare_variants"} and step.status == "waiting":
                job = get_job(session, step.result["job_id"], plan.dataset_id)
                if job.state == "completed":
                    if step.operation == "compare_variants":
                        step.result = {**step.result, "scenario_id": job.result["scenario"]["scenario_id"]}
                    else:
                        step.result = {**step.result, **(job.result or {})}
                    step.status = "completed"
                elif job.state in {"failed", "cancelled", "interrupted"}:
                    step.status, step.error_code = "error", job.error_code or job.state
                    plan.state = "blocked"
            if step.operation == "compare_variants" and step.status == "completed":
                from glassflow.modules.cutting.scenarios import get_scenario
                if step.result.get("scenario_id"):
                    plan.decision_scenario = get_scenario(session, plan.dataset_id, step.result["scenario_id"])
                    if plan.decision_scenario.state == "stale":
                        plan.state, plan.missing_facts = "stale", ["Снимок вариантов изменился; нужно новое сравнение."]
                        return
        self.steps(plan)
        if all(step.status == "completed" for step in plan.steps):
            plan.state = "completed"
        elif any(step.status == "error" for step in plan.steps):
            plan.state = "blocked"
        elif plan.basket_id:
            plan.state = "running"

    def preview(self, plan_id, body, key, correlation):
        with write_transaction(self.factory) as session:
            def action():
                plan = self.load(session, body.dataset_id, plan_id, body.expected_version)
                self.owner(plan, body)
                self.refresh(session, plan)
                return self.save(session, plan, correlation, "preview")
            return idempotent(session, body.dataset_id, f"intent.preview:{plan_id}", key,
                body.model_dump(mode="json"), action)

    def confirm(self, plan_id, body, key, correlation):
        if not body.human_confirmed:
            raise AppError(422, "INTENT_CONFIRM_REQUIRED", "Подтвердите выбранное действие явно.")
        with write_transaction(self.factory) as session:
            def action():
                plan = self.load(session, body.dataset_id, plan_id, body.expected_version)
                self.owner(plan, body)
                step = next((s for s in plan.steps if s.step_id == body.step_id), None)
                if step is None:
                    raise AppError(422, "INTENT_STEP_UNKNOWN", "Нет такого разрешённого шага.")
                # Semantic retry survives a new transport key, but only for the same actor/plan.
                if step.status == "completed":
                    return plan.model_dump(mode="json")
                if plan.basket_id and body.expected_basket_version != plan.basket_version:
                    raise AppError(409, "INTENT_BASKET_VERSION_REQUIRED", "Обновите версию корзины перед действием.")
                self.refresh(session, plan)
                previous_job = None
                if (body.retry_failed and step.operation in {"joint_selection", "compare_variants"} and step.status == "error"
                        and all(next(s for s in plan.steps if s.step_id == dep).status == "completed"
                                for dep in step.depends_on)):
                    previous_job = step.result.get("job_id")
                    step.status, plan.state = "ready", "running"
                if plan.state in {"stale", "needs_clarification"} or step.status != "ready":
                    raise AppError(409, "INTENT_STEP_BLOCKED", "Шаг пока недоступен: проверьте зависимости и факты.")
                if plan.basket_id:
                    self.commands.load_basket(session, plan.dataset_id, plan.basket_id, body.expected_basket_version)
                value = self.commands.apply(session, plan, step, body, correlation)
                if previous_job:
                    value["previous_job_ids"] = [*step.result.get("previous_job_ids", []), previous_job]
                step.result, step.error_code = value, None
                step.status = "waiting" if step.operation in {"joint_selection", "compare_variants"} else "completed"
                if value.get("basket_id"):
                    plan.basket_id, plan.basket_version = value["basket_id"], value["basket_version"]
                self.refresh(session, plan)
                return self.save(session, plan, correlation, "apply:" + step.operation)
            return idempotent(session, body.dataset_id, f"intent.confirm:{plan_id}:{body.step_id}", key,
                body.model_dump(mode="json"), action)
