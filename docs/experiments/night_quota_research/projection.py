"""Development-only quota projection for complete coordinate witnesses."""
from collections import defaultdict
from dataclasses import dataclass

from glassflow.contracts.cutting import CutPlan, Placement
from glassflow.modules.cutting.conversion import to_assignment, to_placement
from glassflow.modules.cutting.domain import NEW, Assignment
from glassflow.modules.cutting.engine import CuttingEngine
from glassflow.modules.cutting.proofs import normalised
from glassflow.modules.cutting.scenarios import canonical_candidate
from glassflow.modules.cutting.solver import CuttingSolver, SolverSettings


@dataclass(frozen=True)
class Projection:
    best: CutPlan
    projected: CutPlan | None
    released: tuple[str, ...]
    reason: str


def choose(incumbent, proposal):
    """Inputs are feasible on the same snapshot; retain the full incumbent on equal scores."""
    def key(plan):
        return plan.metrics.covered_area_mm2, plan.metrics.fully_covered_orders

    return proposal if proposal is not None and key(proposal) > key(incumbent) else incumbent


def candidate(data, template, placements, stage):
    # A new proposal receives its own identity; no stale proof, issues or NEW reasons.
    draft = CutPlan(dataset_id=data.dataset_id, plan_id=stage, revision=0, status="draft",
                    search_status="feasible", source="solver", placements=placements,
                    free_original_remnant_ids=[], config=data.config, requested_locks=data.locks,
                    metrics=template.metrics.model_copy(update={"new_reasons": {}}))
    verified = canonical_candidate(data, draft)
    if verified is not None:
        verified.status = "validated"
    return verified


def project(data, raw, incumbent):
    best = canonical_candidate(data, incumbent)
    if best is None:
        raise ValueError("A verified incumbent on the original snapshot is required")
    relaxed = data.model_copy(update={"config": data.config.model_copy(update={"minimum_free_remnants": 0})})
    checked = canonical_candidate(relaxed, raw)
    if checked is None:
        return Projection(best, None, (), "invalid_before_quota")
    deficit = data.config.minimum_free_remnants - len(checked.free_original_remnant_ids)
    if deficit <= 0:
        proposal = candidate(data, best, checked.placements, "quota-already-met")
        return Projection(choose(best, proposal), proposal, (), "already_feasible")

    snap = normalised(data)
    protected = (set(data.occupied_remnant_ids) | set(data.unavailable_remnant_ids)
                 | {p.remnant_id for p in data.locks if p.lock_kind != "none"})
    losses = defaultdict(int)
    for row in checked.placements:
        if row.remnant_id == NEW or row.remnant_id in protected:
            continue
        stock = snap.remnants[row.remnant_id]
        if stock.original and stock.status == "available":
            losses[row.remnant_id] += snap.parts[row.part_id].area
    if len(losses) < deficit:
        return Projection(best, None, (), "insufficient_releasable_groups")
    released = tuple(sorted(losses, key=lambda rid: (losses[rid], rid))[:deficit])
    released_set = set(released)
    rows = [Placement(part_id=p.part_id, remnant_id=NEW) if p.remnant_id in released_set else p
            for p in checked.placements]
    proposal = candidate(data, best, rows, "quota-projection")
    if proposal is None:
        return Projection(best, None, (), "failed_final_validation")
    return Projection(choose(best, proposal), proposal, released, "projected")


def first_greedy(data, *, masked=()):
    """Produce explicit rows. Only a downstream full-snapshot checker can accept them."""
    full = normalised(data)
    occupied = set(data.occupied_remnant_ids)
    fixed = {p.part_id: to_assignment(p) for p in data.locks if p.remnant_id in occupied
             and p.lock_kind == "placement"}
    reduced = CuttingEngine._reduced(full, set(fixed), occupied)
    solver = CuttingSolver(reduced, SolverSettings(profile="quick", seed=data.config.seed,
        time_limit_seconds=1, workers=1, minimum_free_remnants=data.config.minimum_free_remnants),
        unavailable=set(data.unavailable_remnant_ids) | set(masked), occupied=occupied,
        locks=[to_assignment(p) for p in data.locks if p.remnant_id not in occupied])
    assignments = solver.tempered_matching()
    assignments.update(solver.greedy_global(0, *solver.greedy_config(0)))
    assignments.update(fixed)
    return [to_placement(assignments.get(pid, Assignment(pid, NEW))) for pid in full.part_order]


def refit(data, projection):
    if projection.reason != "projected":
        return projection.best, None
    fixed_free = projection.projected.free_original_remnant_ids
    rows = first_greedy(data, masked=fixed_free)
    proposal = candidate(data, projection.best, rows, "quota-masked-refit")
    return choose(projection.best, proposal), proposal
