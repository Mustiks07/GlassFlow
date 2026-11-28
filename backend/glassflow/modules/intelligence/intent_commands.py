"""Canonical adapters for intent plans: no duplicate stock, pricing or CRM rules."""

from typing import Protocol

from glassflow.core.errors import AppError


class IntentCommands(Protocol):
    def workspace(self, session, dataset_id): ...
    def load_basket(self, session, dataset_id, basket_id, expected_version=None): ...
    def apply(self, session, plan, step, body, correlation): ...


class CanonicalIntentCommands:
    def __init__(self, services, intelligence=None):
        self.services, self.intelligence = services, intelligence

    def workspace(self, session, dataset_id):
        from glassflow.modules.platform.imports import dataset
        if dataset(session, dataset_id).mode != "workspace":
            raise AppError(409, "WORKSPACE_REQUIRED", "План создаётся в рабочей копии.")

    def load_basket(self, session, dataset_id, basket_id, expected_version=None):
        from glassflow.modules.platform.baskets import load, recheck
        basket = load(session, dataset_id, basket_id, expected_version)
        return recheck(session, basket, self.services, "intent-recheck")

    @staticmethod
    def binding(plan, basket, body):
        from glassflow.contracts.baskets import BasketBind, BasketLineRef
        return BasketBind(dataset_id=plan.dataset_id, expected_version=basket.version, operator=body.operator,
            note=body.note, lines=[BasketLineRef(line_id=line.line_id, quote_id=line.quote.quote_id,
                quote_revision=line.quote.revision) for line in plan.lines])

    def apply(self, session, plan, step, body, correlation):
        from glassflow.core.jobs import enqueue, get_job, job_dto
        from glassflow.modules.platform import baskets
        if step.operation == "create_basket":
            from glassflow.contracts.baskets import BasketCreate, BasketLineDraft
            from glassflow.contracts.intelligence import QuoteConfirmRequest
            if self.intelligence is None:
                raise AppError(503, "INTENT_PRICING_UNAVAILABLE", "Не подключён общий сервис расчётов.")
            for line in plan.lines:
                line.quote = self.intelligence.confirm_quote(line.quote.quote_id, QuoteConfirmRequest(
                    dataset_id=plan.dataset_id, expected_revision=line.quote.revision, confirmed_by=body.operator),
                    f"intent:{plan.plan_id}:{line.line_id}", session=session)
            basket = baskets.create(session, BasketCreate(dataset_id=plan.dataset_id,
                customer_ref=plan.customer_ref, request_text=plan.request_text,
                lines=[BasketLineDraft(line_id=line.line_id, text=line.text, request=line.request,
                    clarification=line.clarification) for line in plan.lines]), correlation)
            return {"basket_id": basket.basket_id, "basket_version": basket.version}
        if step.operation == "draft_reminder":
            from glassflow.contracts.crm import ReminderRequest
            from glassflow.modules.crm import service
            value = service.create_reminder(session, ReminderRequest(dataset_id=plan.dataset_id,
                recipient_client_id=plan.customer_ref, source_app_ids=plan.reminder.source_app_ids,
                owner=plan.reminder.owner, subject_type="interest"), self.services, correlation)
            return {"reminder_id": value["reminder_id"], "state": value["state"], "outbound_sent": False}
        basket = baskets.load(session, plan.dataset_id, plan.basket_id, body.expected_basket_version)
        if basket.customer_ref != plan.customer_ref:
            raise AppError(409, "INTENT_OWNER_CHANGED", "Корзина относится к другому клиенту.")
        if step.operation == "joint_selection":
            from glassflow.modules.cutting.workflows import selection_input
            snapshot = selection_input(session, basket, self.binding(plan, basket, body))
            job = enqueue(session, plan.dataset_id, "basket.selection", snapshot)
            session.flush()
            return {"job_id": job.id, "state": job_dto(job).state}
        if step.operation == "compare_variants":
            from glassflow.contracts.cutting import ScenarioSolveRequest, SolverConfig
            from glassflow.modules.cutting.scenarios import prepare_scenario_job
            selection = next(s for s in plan.steps if s.operation == "joint_selection")
            payload = prepare_scenario_job(session, ScenarioSolveRequest(dataset_id=plan.dataset_id,
                selection_ref=selection.result["selection_ref"], strategies=["max_area", "whole_orders"],
                area_concession_mm2=plan.area_concession_mm2,
                config=SolverConfig(profile="quick", time_limit_seconds=plan.comparison_budget_seconds,
                    minimum_free_remnants=0)))
            job = enqueue(session, plan.dataset_id, "cutting.scenarios", payload)
            session.flush()
            return {"job_id": job.id, "state": job.state}
        if step.operation == "choose_variant":
            from glassflow.contracts.cutting import ScenarioConfirmRequest
            from glassflow.modules.cutting.scenarios import confirm_scenario
            if plan.decision_scenario is None or body.candidate_id is None or body.expected_scenario_version is None:
                raise AppError(422, "INTENT_VARIANT_REQUIRED", "Выберите полный вариант и подтвердите его версии.")
            scenario = confirm_scenario(session, plan.decision_scenario.scenario_id, ScenarioConfirmRequest(
                dataset_id=plan.dataset_id, expected_version=body.expected_scenario_version,
                candidate_id=body.candidate_id, expected_remnant_versions=body.expected_remnant_versions,
                owner_context=f"basket:{basket.basket_id}:{basket.revision}"))
            plan.decision_scenario = scenario
            return {"scenario_id": scenario.scenario_id, "candidate_id": scenario.selected_candidate_id,
                    "selection_ref": scenario.selected_selection_ref, "selection_version": scenario.selected_selection_version}
        if step.operation == "bind":
            binding = self.binding(plan, basket, body)
            selection = next((s for s in plan.steps if s.operation == "joint_selection"), None)
            chosen = next((s for s in plan.steps if s.operation == "choose_variant"), None)
            if chosen:
                if chosen.status != "completed":
                    raise AppError(409, "INTENT_VARIANT_REQUIRED", "Сначала подтвердите выбор полного варианта.")
                binding.selection_ref = chosen.result["selection_ref"]
                binding.selection_version = chosen.result["selection_version"]
            elif selection and selection.result.get("job_id"):
                job = get_job(session, selection.result["job_id"], plan.dataset_id)
                if job.state != "completed" or not job.result:
                    raise AppError(409, "INTENT_SELECTION_NOT_READY", "Совместный подбор ещё не завершён.")
                binding.selection_ref = job.result["selection_ref"]
                binding.selection_version = job.result["selection_version"]
            value = baskets.apply(session, basket.basket_id, binding, "bind", self.services, correlation)
        else:
            from glassflow.contracts.orders import OrderAction
            action = {"warehouse_check": "warehouse-check"}.get(step.operation, step.operation)
            value = baskets.apply(session, basket.basket_id, OrderAction(dataset_id=plan.dataset_id,
                expected_version=basket.version, operator=body.operator, note=body.note), action,
                self.services, correlation)
        if value.get("conflict"):
            raise AppError(409, value["conflict"], "Корзина устарела; требуется повторная проверка.")
        result = value["basket"]
        return {"basket_id": basket.basket_id, "basket_version": result["version"], "state": result["state"]}
