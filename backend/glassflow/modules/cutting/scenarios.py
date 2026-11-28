"""Full versioned portfolio decisions. Preview is pure; human apply uses canonical commands.

The worker receives only pinned data. No stock or business rule is reimplemented here.
"""

import time
from collections import defaultdict
from copy import deepcopy

from sqlalchemy import select

from glassflow.contracts.baskets import BasketBind
from glassflow.contracts.cutting import (
    AreaCertificate,
    CommitPlan,
    CutPlan,
    DecisionScenario,
    DecisionScenarioSummary,
    DecisionSnapshot,
    ScenarioAlternative,
    ScenarioConfirmRequest,
    ScenarioSolveRequest,
    SolveInput,
    SolveRequest,
)
from glassflow.core.errors import AppError
from glassflow.core.models import ObjectRow, SettingsRow, SourceRow, now, uid
from glassflow.core.uow import canonical_hash, get_object

from .conversion import to_assignment
from .domain import NEW
from .engine import CuttingEngine
from .models import CutReservation
from .proofs import RULES, create_certificate, feasible_metrics, normalised, snapshot_hash, verify_certificate
from .service import CuttingError, CuttingService
from .solver import CuttingSolver, Pattern, SolverSettings


def prepare_scenario_job(session, body: ScenarioSolveRequest):
    """Short caller-owned read; reusable by recovery and typed-intent workflows."""
    service = CuttingService(session)
    selection_context = None
    if body.selection_ref:
        from glassflow.modules.platform.baskets import load

        from .workflows import selection_input

        previous = get_object(session, body.dataset_id, "cut_selection", body.selection_ref).data
        basket = load(session, body.dataset_id, previous["basket_id"])
        if basket.input_hash != previous["input_hash"]:
            raise AppError(409, "SCENARIO_SELECTION_STALE", "Строки корзины изменились; пересоберите совместный план.")
        selection_context = selection_input(session, basket, BasketBind.model_validate(previous["binding"]))
        data = SolveInput.model_validate(selection_context["cutting_snapshot"])
        data.config = body.config
        baseline = CutPlan.model_validate(previous["plan"])
    else:
        baseline = service.get_plan(body.dataset_id, body.base_plan_id) if body.base_plan_id else service.active_plan(body.dataset_id)
        locks = {p.part_id: p for p in (baseline.requested_locks if baseline else [])}
        for p in body.locks:
            previous_lock = locks.get(p.part_id)
            if previous_lock and previous_lock.lock_kind != "none" and (
                p.lock_kind == "none" or p.remnant_id != previous_lock.remnant_id or
                (previous_lock.lock_kind == "placement" and (p.x_mm, p.y_mm, p.rot) !=
                 (previous_lock.x_mm, previous_lock.y_mm, previous_lock.rot))
            ):
                raise AppError(409, "LOCK_OVERRIDE_FORBIDDEN", "Сначала измените закрепление явной правкой исходного плана.")
            locks[p.part_id] = p
        data = service.solve_input(SolveRequest(dataset_id=body.dataset_id, base_plan_id=body.base_plan_id,
                                                config=body.config, locks=list(locks.values())))
    if body.selection_ref:
        data.locks = list(body.locks)
    if "free_original" in body.strategies and (not body.free_remnant_ids or not set(body.free_remnant_ids) <= {
        r.remnant_id for r in data.remnants if r.original
    }):
        raise AppError(422, "SCENARIO_FREE_TARGETS_REQUIRED", "Выберите существующие исходные куски для освобождения.")
    if "preserve_known_orders" in body.strategies and (not body.protected_order_ids or not set(body.protected_order_ids) <= {
        p.order_id for p in data.parts
    }):
        raise AppError(422, "SCENARIO_KNOWN_ORDERS_REQUIRED", "Выберите реальные известные заказы.")
    originals = {r.remnant_id: r for r in data.remnants}
    seen = set()
    for interval in body.measurement_intervals:
        if interval.remnant_id in seen or interval.remnant_id not in originals:
            raise AppError(422, "INTERVAL_REMNANT_INVALID", "Повтор или неизвестный кусок в интервале замера.")
        seen.add(interval.remnant_id)
        if interval.nominal != originals[interval.remnant_id].dimensions or not all(
            getattr(interval.low, axis) <= getattr(interval.nominal, axis) <= getattr(interval.high, axis)
            for axis in ("length_mm", "width_mm")
        ):
            raise AppError(409, "INTERVAL_NOMINAL_CHANGED", "Номинальный замер должен совпадать с текущим; low ≤ nominal ≤ high.")
    if body.profile == "operator_interval_lower" and not body.measurement_intervals:
        raise AppError(422, "INTERVAL_REQUIRED", "Для устойчивого профиля нужны подтверждённые интервалы оператора.")
    # Reserved/consumed commitments are independently versioned, including ownership.
    reservations = session.scalars(select(CutReservation).where(
        CutReservation.dataset_id == body.dataset_id).order_by(CutReservation.id)).all()
    objects = session.scalars(select(ObjectRow).where(ObjectRow.dataset_id == body.dataset_id,
        ObjectRow.kind.in_(["order_sheet", "basket", "reminder", "recovery_hold", "cut_execution_progress"])).order_by(ObjectRow.kind, ObjectRow.id)).all()
    sources = session.scalars(select(SourceRow).where(SourceRow.dataset_id == body.dataset_id).order_by(SourceRow.kind)).all()
    commitments = {"objects": [{"kind": o.kind, "id": o.id, "version": o.version, "hash": canonical_hash(o.data)} for o in objects],
        "reservations": [{"id": r.id, "version": r.version, "status": r.status, "owner": r.owner_context} for r in reservations]}
    source_hashes = {s.kind: s.sha256 for s in sources}
    from glassflow.modules.intelligence.models import MappingOverrideRow
    mappings = session.scalars(select(MappingOverrideRow).where(MappingOverrideRow.dataset_id == body.dataset_id)
                               .order_by(MappingOverrideRow.catalog_product_id, MappingOverrideRow.version)).all()
    active_kb = None
    if any(s.kind == "kb" for s in sources):
        from glassflow.modules.platform.kb import kb_head
        active_kb = kb_head(session, body.dataset_id)
    ai_settings = session.get(SettingsRow, "ai")
    settings_versions = {"ai": ai_settings.version if ai_settings else 0,
                         "kb_head": active_kb["version"] if active_kb else 0}
    catalog_state = {"active_kb": active_kb,
        "mappings": [{"product": m.catalog_product_id, "version": m.version, "material": m.material_id,
                      "status": m.status, "kb_version": m.kb_version} for m in mappings],
        "settings_versions": settings_versions}
    actual = data.model_dump(mode="json")
    if body.profile == "operator_interval_lower":
        for interval in body.measurement_intervals:
            originals[interval.remnant_id].dimensions = interval.low.model_copy(deep=True)
    snapshot = DecisionSnapshot(snapshot_sha256="", geometry_sha256=snapshot_hash(data), rules_sha256=canonical_hash(RULES),
        inventory_version=service.inventory_token(body.dataset_id), remnant_versions={r.remnant_id: r.version for r in data.remnants},
        reservation_versions={r.id: r.version for r in reservations}, commitments_sha256=canonical_hash(commitments),
        source_sha256=source_hashes, profile=body.profile, catalog_state_sha256=canonical_hash(catalog_state),
        settings_versions=settings_versions)
    snapshot.snapshot_sha256 = canonical_hash({"snapshot": snapshot.model_dump(mode="json"), "request": body.model_dump(mode="json")})
    return {"dataset_id": body.dataset_id, "request": body.model_dump(mode="json"),
        "snapshot": snapshot.model_dump(mode="json"), "cutting_snapshot": data.model_dump(mode="json"),
        "actual_cutting_snapshot": actual, "baseline": baseline.model_dump(mode="json") if baseline else None,
        "selection_context": selection_context}


def canonical_candidate(data, plan):
    """Recompute metrics on the COMMON snapshot; worker's metrics and labels are not evidence."""
    checked = feasible_metrics(data, plan)
    if checked is None:
        return None
    metrics, free = checked
    return plan.model_copy(update={"metrics": metrics, "free_original_remnant_ids": free}, deep=True)


def robust_valid(data, request, plan):
    if request.profile != "operator_interval_lower":
        return True
    high = data.model_copy(deep=True)
    by_id = {r.remnant_id: r for r in high.remnants}
    for interval in request.measurement_intervals:
        by_id[interval.remnant_id].dimensions = interval.high
    # Both endpoints are required for tempered ±2 matching. For ordinary
    # axis-aligned pieces the lower bound controls fit; no probability is invented.
    return CuttingEngine().validate(high, plan).valid


class _NoIncumbent:
    def __init__(self, context, on_incumbent=None, deadline=None):
        self.deadline = deadline
        self.context = context
        self.on_incumbent = on_incumbent

    def cancelled(self):
        return bool((self.context is not None and self.context.cancelled()) or
                    (self.deadline is not None and time.perf_counter() >= self.deadline))

    def incumbent(self, value):
        # Only a complete bundle validated against its snapshot is published.
        if self.on_incumbent is not None:
            self.on_incumbent(value)

    def progress(self, stage, done, total):
        if self.context is not None:
            self.context.progress("scenario_" + stage, done, total)


class _OrderSolver(CuttingSolver):
    def __init__(self, *args, area_floor, **kwargs):
        self.area_floor = area_floor
        super().__init__(*args, **kwargs)

    def key(self, outcome):
        return (outcome.locks_satisfied, outcome.meets_min_free, outcome.covered_area >= self.area_floor,
                outcome.full_orders, outcome.covered_area, *self._secondary(outcome))


def _whole_order_candidate(data, baseline, seconds, context, concession):
    full = normalised(data)
    settings = SolverSettings(profile="quick", seed=data.config.seed, time_limit_seconds=max(.001, seconds),
        workers=1, minimum_free_remnants=data.config.minimum_free_remnants)
    solver = _OrderSolver(full, settings, unavailable=set(data.unavailable_remnant_ids),
        occupied=set(data.occupied_remnant_ids), locks=[to_assignment(p) for p in data.locks],
        previous={p.part_id: to_assignment(p) for p in baseline.placements if p.remnant_id != NEW},
        callbacks=_NoIncumbent(context), area_floor=max(0, baseline.metrics.covered_area_mm2 - concession))
    # Seed the existing verified incumbent into both the portfolio and its full pattern pool.
    groups = defaultdict(list)
    for p in baseline.placements:
        if p.remnant_id != NEW:
            groups[p.remnant_id].append(p)
    for rid, placements in groups.items():
        solver.pool.add(Pattern(rid, tuple((p.part_id, p.x_mm, p.y_mm, p.rot) for p in placements),
            sum(full.parts[p.part_id].area for p in placements)))
    solver.run()
    solver.offer({p.part_id: to_assignment(p) for p in baseline.placements if p.remnant_id != NEW}, "scenario_baseline")
    if not solver.should_stop(reserve=.05):
        chosen, _ = solver.milp_select(secondary_floor=max(0, baseline.metrics.covered_area_mm2 - concession))
        if chosen:
            solver.offer(solver.to_assignments(chosen), "scenario_whole_orders")
    outcome = solver.best
    return CuttingEngine._plan(full, data, data.config, outcome, outcome.assignments,
        set(data.unavailable_remnant_ids), {"engine": "scenario-whole-orders/1"}, solver.started)


def solve_scenarios(payload, context):
    request = ScenarioSolveRequest.model_validate(payload["request"])
    data = SolveInput.model_validate(payload["cutting_snapshot"])
    start = time.perf_counter()
    deadline = start + request.config.time_limit_seconds
    bridge = _NoIncumbent(context)
    baseline = CutPlan.model_validate(payload["baseline"]) if payload.get("baseline") else None
    comparison_reference = None if baseline is None else baseline.model_copy(deep=True)
    reference_current = baseline is not None and canonical_candidate(data, baseline) is not None
    candidate_ids = {strategy: uid() for strategy in dict.fromkeys(request.strategies)}
    certificate = create_certificate(data, seconds=max(.001, min(.1, deadline - time.perf_counter())))
    sealed = {}
    last_published = {"id": None, "quality": None, "milestones": -1, "at": 0.0}

    def bundle(current_baseline, known, reason):
        def plan_signature(plan):
            return None if plan is None else {"placements": [p.model_dump(mode="json") for p in plan.placements],
                "metrics": plan.metrics.model_dump(mode="json"), "free": plan.free_original_remnant_ids}
        signature = canonical_hash({"baseline": plan_signature(current_baseline), "reason": reason,
            "alternatives": [{"strategy": a.strategy, "status": a.status, "plan": plan_signature(a.plan),
                              "changed": a.changed_part_ids} for a in known]})
        if signature in sealed:
            return deepcopy(sealed[signature])
        value = {"scenario": DecisionScenario(dataset_id=request.dataset_id, scenario_id=uid(),
            version=0, state="ready", snapshot=DecisionSnapshot.model_validate(payload["snapshot"]),
            baseline=current_baseline, alternatives=known, request=request, stop_reason=reason, created_at=now(),
            comparison_reference=comparison_reference, reference_is_current_feasible=reference_current).model_dump(mode="json"),
            "capture": payload, "certificate": certificate.model_dump(mode="json")}
        sealed[signature] = deepcopy(value)
        return value

    def checkpoint(current_plan, known=()):
        if context is None or not hasattr(context, "incumbent"):
            return
        current_baseline = canonical_candidate(data, current_plan)
        if current_baseline is None:
            return
        completed = {a.strategy: a.model_copy(deep=True) for a in known}
        all_alternatives = []
        for strategy in dict.fromkeys(request.strategies):
            alternative = completed.get(strategy)
            if alternative is None:
                alternative = ScenarioAlternative(candidate_id=candidate_ids[strategy], strategy=strategy,
                    status="not_found", explanation_ru="Этот поиск ещё не завершён; сохранён полный допустимый базовый план.")
                if strategy == "max_area" and robust_valid(data, request, current_baseline):
                    reference = {p.part_id: p for p in (comparison_reference or current_baseline).placements}
                    changed = [p.part_id for p in current_baseline.placements if p.part_id not in reference or
                        (p.remnant_id, p.x_mm, p.y_mm, p.rot) != (reference[p.part_id].remnant_id,
                            reference[p.part_id].x_mm, reference[p.part_id].y_mm, reference[p.part_id].rot)]
                    alternative.plan = current_baseline.model_copy(deep=True)
                    alternative.status = "available" if changed else "same_as_baseline"
                    alternative.changed_part_ids = changed
                    alternative.free_original_remnant_ids = current_baseline.free_original_remnant_ids
                    alternative.new_part_ids = [p.part_id for p in current_baseline.placements if p.remnant_id == NEW]
                    alternative.explanation_ru = "Проверенный полный базовый план; остальные поиски ещё не завершены."
            if alternative.plan:
                alternative.proof = verify_certificate(data, certificate, alternative.plan)
            all_alternatives.append(alternative)
        value = bundle(current_baseline, all_alternatives, "search_in_progress")
        plans = [current_baseline, *(a.plan for a in all_alternatives if a.plan)]
        quality = max((p.metrics.covered_area_mm2, p.metrics.fully_covered_orders) for p in plans)
        changed_state = (last_published["id"] != value["scenario"]["scenario_id"])
        significant = (last_published["quality"] is None or quality > last_published["quality"] or
                       len(known) > last_published["milestones"])
        if changed_state and (significant or time.perf_counter() - last_published["at"] >= .25):
            context.incumbent(value)
            last_published.update(id=value["scenario"]["scenario_id"], quality=quality,
                                  milestones=len(known), at=time.perf_counter())

    if not reference_current:
        task = data.model_copy(deep=True)
        task.config.time_limit_seconds = max(1, request.config.time_limit_seconds // 3)
        baseline = CuttingEngine().solve(task, _NoIncumbent(context, on_incumbent=checkpoint))
    baseline = canonical_candidate(data, baseline)
    if baseline is None:
        raise ValueError("No complete independently valid baseline for these hard constraints")
    checkpoint(baseline)
    def alternative_for(strategy, candidate, explanation):
        before = {p.part_id: p for p in (comparison_reference or baseline).placements}
        changed = [] if candidate is None else [a.part_id for a in candidate.placements
            if a.part_id not in before or (a.remnant_id, a.x_mm, a.y_mm, a.rot) != (before[a.part_id].remnant_id,
                before[a.part_id].x_mm, before[a.part_id].y_mm, before[a.part_id].rot)]
        return ScenarioAlternative(candidate_id=candidate_ids[strategy], strategy=strategy,
            status="not_found" if candidate is None else ("available" if changed else "same_as_baseline"),
            plan=candidate, explanation_ru=explanation if candidate else "Вариант не найден; обязательства и склад не изменены.",
            delta_covered_area_mm2=0 if candidate is None else candidate.metrics.covered_area_mm2 - baseline.metrics.covered_area_mm2,
            delta_fully_covered_orders=0 if candidate is None else candidate.metrics.fully_covered_orders - baseline.metrics.fully_covered_orders,
            changed_part_ids=changed, new_part_ids=[] if candidate is None else [p.part_id for p in candidate.placements if p.remnant_id == NEW],
            free_original_remnant_ids=[] if candidate is None else candidate.free_original_remnant_ids)

    alternatives = []
    for strategy in dict.fromkeys(request.strategies):
        candidate = None
        explanation = "Вариант не найден в выделенном бюджете; это не доказательство невозможности."
        remaining = deadline - time.perf_counter()
        if strategy in {"max_area", "min_changes"}:
            candidate = baseline.model_copy(deep=True)
            explanation = ("Текущий допустимый план по площади; глобальный максимум требует сертификата."
                if strategy == "max_area" else "Стабильный кандидат среди найденных полных планов; изменения сравниваются с явно указанным исходным планом.")
            if strategy == "max_area" and remaining > .1 and not bridge.cancelled():
                task = data.model_copy(deep=True)
                task.previous_placements = list(baseline.placements)
                allocation = remaining / (len(candidate_ids) - len(alternatives))
                task.config.time_limit_seconds = max(1, int(allocation))
                end = time.perf_counter() + allocation

                def keep_area(proposal):
                    nonlocal candidate, explanation
                    checked = canonical_candidate(data, proposal)
                    if checked is None or not robust_valid(data, request, checked):
                        return
                    key = (checked.metrics.covered_area_mm2, checked.metrics.fully_covered_orders)
                    if key[0] < baseline.metrics.covered_area_mm2:
                        return
                    if robust_valid(data, request, candidate) and key <= (
                            candidate.metrics.covered_area_mm2, candidate.metrics.fully_covered_orders):
                        return
                    candidate = checked
                    explanation = "Сохранён лучший найденный допустимый вариант по площади и целым заказам при равной площади."
                    checkpoint(baseline, [*alternatives, alternative_for(strategy, candidate, explanation)])

                keep_area(CuttingEngine().solve(task, _NoIncumbent(context, on_incumbent=keep_area, deadline=end)))
        elif strategy == "whole_orders":
            # The complete validated baseline is already a feasible point of
            # this objective, even when no search time remains. A timeout must
            # not turn an existing valid alternative into `not_found`.
            candidate = baseline.model_copy(deep=True)
            explanation = "Проверенный базовый вариант сохранён; улучшение числа целых заказов за оставшийся бюджет не найдено."
            if remaining > .1 and not bridge.cancelled():
                task = data.model_copy(deep=True)
                task.config.time_limit_seconds = max(1, int(remaining / max(1, len(request.strategies) - len(alternatives))))
                attempted = _whole_order_candidate(task, baseline, min(remaining, task.config.time_limit_seconds),
                                                   context, request.area_concession_mm2)
                checked = canonical_candidate(data, attempted)
                if checked is not None and robust_valid(data, request, checked) and checked.metrics.covered_area_mm2 >= baseline.metrics.covered_area_mm2 - request.area_concession_mm2:
                    candidate = checked
                    explanation = f"Поиск целых заказов с допустимой уступкой площади до {request.area_concession_mm2} мм². Оптимальность не доказана."
        elif remaining > .1 and not bridge.cancelled():
            task = data.model_copy(deep=True)
            task.config.time_limit_seconds = max(1, int(remaining / max(1, len(request.strategies) - len(alternatives))))
            if strategy == "free_original" and request.free_remnant_ids:
                known = {r.remnant_id for r in data.remnants if r.original}
                if not set(request.free_remnant_ids) <= known:
                    raise ValueError("Free targets must be existing original remnants")
                task.unavailable_remnant_ids = sorted(set(task.unavailable_remnant_ids) | set(request.free_remnant_ids))
                candidate = CuttingEngine().solve(task, bridge)
                explanation = "Полный альтернативный план освобождает указанные исходные куски; цена продажи не является выручкой."
            elif strategy == "preserve_known_orders" and request.protected_order_ids:
                order_of = {p.part_id: p.order_id for p in data.parts}
                known = set(order_of.values())
                if not set(request.protected_order_ids) <= known:
                    raise ValueError("Protected orders must exist in the snapshot")
                protected = [p for p in baseline.placements if order_of[p.part_id] in request.protected_order_ids]
                if protected and all(p.remnant_id != NEW for p in protected):
                    locks = {p.part_id: p for p in task.locks}
                    locks.update({p.part_id: p.model_copy(update={"lock_kind": "placement"}) for p in protected})
                    task.locks = list(locks.values())
                    candidate = CuttingEngine().solve(task, bridge)
                    explanation = "Сохранены размещения указанных известных заказов; будущий спрос не придуман."
        candidate = None if candidate is None else canonical_candidate(data, candidate)
        valid = candidate is not None and robust_valid(data, request, candidate)
        if valid and strategy == "whole_orders" and candidate.metrics.covered_area_mm2 < baseline.metrics.covered_area_mm2 - request.area_concession_mm2:
            valid = False
        if valid and strategy == "free_original" and set(request.free_remnant_ids) & {
            p.remnant_id for p in candidate.placements if p.remnant_id != NEW}:
            valid = False
        if not valid:
            candidate = None
        alternatives.append(alternative_for(strategy, candidate, explanation))
        checkpoint(baseline, alternatives)
    # Stability is evaluated against the preserved approved/historical reference,
    # never against a silently substituted repaired baseline.
    reference = {p.part_id: p for p in (comparison_reference or baseline).placements}
    def changed_from_reference(plan):
        return [p.part_id for p in plan.placements if p.part_id not in reference or
            (p.remnant_id, p.x_mm, p.y_mm, p.rot) != (reference[p.part_id].remnant_id,
                reference[p.part_id].x_mm, reference[p.part_id].y_mm, reference[p.part_id].rot)]
    options = [a.plan for a in alternatives if a.plan and a.plan.metrics.covered_area_mm2 >=
               baseline.metrics.covered_area_mm2 - request.area_concession_mm2]
    for alternative in alternatives:
        if alternative.strategy == "min_changes" and options:
            alternative.plan = min(options, key=lambda p: (len(changed_from_reference(p)), -p.metrics.covered_area_mm2)).model_copy(deep=True)
            alternative.changed_part_ids = changed_from_reference(alternative.plan)
            alternative.status = "available" if alternative.changed_part_ids else "same_as_baseline"
            alternative.delta_covered_area_mm2 = alternative.plan.metrics.covered_area_mm2 - baseline.metrics.covered_area_mm2
            alternative.delta_fully_covered_orders = alternative.plan.metrics.fully_covered_orders - baseline.metrics.fully_covered_orders
            alternative.free_original_remnant_ids = alternative.plan.free_original_remnant_ids
            alternative.new_part_ids = [p.part_id for p in alternative.plan.placements if p.remnant_id == NEW]
            alternative.explanation_ru = "Наименьшее число изменений среди найденных допустимых полных вариантов; глобальный минимум не доказан."
    # One independently verified global area certificate, explicitly scoped away
    # from whole-order/stability optimality. Failure cannot erase a valid plan.
    for alternative in alternatives:
        if alternative.plan:
            alternative.proof = verify_certificate(data, certificate, alternative.plan)
    result = bundle(baseline, alternatives, "cancelled" if bridge.cancelled() else (
        "time_limit" if time.perf_counter() >= deadline else "completed"))
    if context is not None and hasattr(context, "incumbent"):
        context.incumbent(result)
    return result


def validate_scenarios(payload, result):
    try:
        scenario = DecisionScenario.model_validate(result["scenario"])
        data = SolveInput.model_validate(payload["cutting_snapshot"])
        if (result["capture"] != payload or scenario.snapshot != DecisionSnapshot.model_validate(payload["snapshot"])
                or scenario.request != ScenarioSolveRequest.model_validate(payload["request"])
                or scenario.dataset_id != data.dataset_id):
            return False
        if (scenario.comparison_reference.model_dump(mode="json") if scenario.comparison_reference else None) != payload.get("baseline"):
            return False
        if canonical_candidate(data, scenario.baseline) != scenario.baseline:
            return False
        request = scenario.request
        certificate = AreaCertificate.model_validate(result["certificate"])
        verify_certificate(data, certificate)
        if [a.strategy for a in scenario.alternatives] != list(dict.fromkeys(request.strategies)):
            return False
        for alternative in scenario.alternatives:
            candidate = alternative.plan
            if candidate is None:
                continue
            if canonical_candidate(data, candidate) != candidate or not robust_valid(data, request, candidate):
                return False
            if alternative.proof != verify_certificate(data, certificate, candidate):
                return False
            if alternative.strategy == "max_area" and candidate.metrics.covered_area_mm2 < scenario.baseline.metrics.covered_area_mm2:
                return False
            if alternative.strategy == "whole_orders" and candidate.metrics.covered_area_mm2 < scenario.baseline.metrics.covered_area_mm2 - request.area_concession_mm2:
                return False
            if alternative.strategy == "free_original" and set(request.free_remnant_ids) & {
                p.remnant_id for p in candidate.placements if p.remnant_id != NEW}:
                return False
            if alternative.strategy == "preserve_known_orders":
                order_of = {p.part_id: p.order_id for p in data.parts}
                before, after = ({p.part_id: p for p in plan.placements} for plan in (scenario.baseline, candidate))
                if any(before[pid].remnant_id == NEW or before[pid].model_dump(exclude={"lock_kind"}) !=
                    after[pid].model_dump(exclude={"lock_kind"}) for pid in before if order_of[pid] in request.protected_order_ids):
                    return False
            if alternative.delta_covered_area_mm2 != candidate.metrics.covered_area_mm2 - scenario.baseline.metrics.covered_area_mm2:
                return False
            reference = {p.part_id: p for p in (scenario.comparison_reference or scenario.baseline).placements}
            changed = [p.part_id for p in candidate.placements if p.part_id not in reference or
                (p.remnant_id, p.x_mm, p.y_mm, p.rot) != (reference[p.part_id].remnant_id,
                    reference[p.part_id].x_mm, reference[p.part_id].y_mm, reference[p.part_id].rot)]
            if changed != alternative.changed_part_ids:
                return False
        return True
    except (KeyError, ValueError, TypeError):
        return False


def store_scenarios(session, dataset_id, result):
    scenario = DecisionScenario.model_validate(result["scenario"])
    if dataset_id != scenario.dataset_id or not validate_scenarios(result["capture"], result):
        raise AppError(409, "SCENARIO_RESULT_INVALID", "Набор полных альтернатив не прошёл проверку.")
    digest = canonical_hash(result)
    existing = session.get(ObjectRow, (dataset_id, "decision_scenario", scenario.scenario_id))
    if existing is not None:
        if existing.data.get("sealed_result_sha256") != digest:
            raise AppError(409, "SCENARIO_ID_REUSED", "Этот ID уже связан с другим неизменяемым результатом.")
        # The operator may already have selected this checkpoint. A repeated
        # final hook must not reset its selected state, version or reservation.
        return existing.data["scenario"]
    try:
        fresh = prepare_scenario_job(session, scenario.request)
    except (AppError, CuttingError):
        fresh = None
    if fresh is None or fresh["snapshot"] != result["capture"]["snapshot"]:
        scenario.state = "stale"
    value = {**result, "scenario": scenario.model_dump(mode="json"), "sealed_result_sha256": digest}
    session.add(ObjectRow(dataset_id=dataset_id, kind="decision_scenario", id=scenario.scenario_id, version=0, data=value))
    return scenario.model_dump(mode="json")


def get_scenario(session, dataset_id, scenario_id):
    row = get_object(session, dataset_id, "decision_scenario", scenario_id)
    scenario = DecisionScenario.model_validate(row.data["scenario"])
    if scenario.state == "ready":
        try:
            fresh = prepare_scenario_job(session, scenario.request)
        except (AppError, CuttingError):
            fresh = None
        if fresh is None or fresh["snapshot"] != row.data["capture"]["snapshot"]:
            scenario.state = "stale"  # Read model only; history is not rewritten.
    from .proofs import stored_certificate

    data = SolveInput.model_validate(row.data["capture"]["cutting_snapshot"])
    cached = stored_certificate(session, data)
    if cached is not None:
        for alternative in scenario.alternatives:
            if alternative.plan is None:
                continue
            report = verify_certificate(data, cached, alternative.plan)
            old = alternative.proof
            if (old is None or report.upper_bound_numerator_mm2 * old.denominator
                    < old.upper_bound_numerator_mm2 * report.denominator):
                alternative.proof = report
    return scenario


def list_scenarios(session, dataset_id, limit=20):
    rows = session.scalars(select(ObjectRow).where(ObjectRow.dataset_id == dataset_id,
        ObjectRow.kind == "decision_scenario").order_by(
            ObjectRow.data["scenario"]["created_at"].as_string().desc()).limit(limit)).all()
    scenarios = [get_scenario(session, dataset_id, row.id) for row in rows]
    return [DecisionScenarioSummary(dataset_id=dataset_id, scenario_id=s.scenario_id, version=s.version,
        state=s.state, profile=s.snapshot.profile, strategies=s.request.strategies, created_at=s.created_at) for s in scenarios]


def confirm_scenario(session, scenario_id, body: ScenarioConfirmRequest):
    row = get_object(session, body.dataset_id, "decision_scenario", scenario_id, body.expected_version)
    scenario = get_scenario(session, body.dataset_id, scenario_id)
    if scenario.state != "ready":
        raise AppError(409, "SCENARIO_STALE", "Сценарий уже применён или изменились исходные факты.")
    candidate = next((a for a in scenario.alternatives if a.candidate_id == body.candidate_id and a.plan), None)
    if candidate is None:
        raise AppError(422, "SCENARIO_CANDIDATE_INVALID", "Выберите полный допустимый вариант этого сценария.")
    used = {p.remnant_id for p in candidate.plan.placements if p.remnant_id != NEW}
    expected = {rid: scenario.snapshot.remnant_versions[rid] for rid in used}
    if expected != body.expected_remnant_versions:
        raise AppError(409, "SCENARIO_VERSIONS_CHANGED", "Подтвердите актуальные версии всех используемых кусков.")
    actual = SolveInput.model_validate(row.data["capture"]["actual_cutting_snapshot"])
    if canonical_candidate(actual, candidate.plan) is None:
        raise AppError(409, "SCENARIO_ACTUAL_INVALID", "Вариант недопустим по актуальному физическому снимку.")
    if scenario.request.selection_ref:
        capture = row.data["capture"]
        selection = {**capture["selection_context"], "cutting_snapshot": capture["actual_cutting_snapshot"],
            "plan": candidate.plan.model_dump(mode="json"), "selection_ref": uid(), "selection_version": 1}
        from .workflows import store_selection
        store_selection(session, body.dataset_id, selection)
        scenario.selected_selection_ref, scenario.selected_selection_version = selection["selection_ref"], 1
    else:
        service = CuttingService(session)
        active = service._active_plan_row(body.dataset_id)
        if active is not None and any(r.owner_context != body.owner_context for r in session.scalars(
            select(CutReservation).where(CutReservation.plan_row_id == active.id, CutReservation.status == "active"))):
            raise AppError(409, "COMMITMENT_OWNER_CHANGED", "Изменение действующих обязательств требует их владельца.")
        plan = service.store_solver_plan(body.dataset_id, candidate.plan)
        service.commit(plan.plan_id, CommitPlan(dataset_id=body.dataset_id, plan_revision=plan.revision,
                                               expected_remnant_versions=expected, owner_context=body.owner_context))
    scenario.version += 1
    scenario.state, scenario.selected_candidate_id = "confirmed", candidate.candidate_id
    row.version, row.data = scenario.version, {**row.data, "scenario": scenario.model_dump(mode="json")}
    return scenario
