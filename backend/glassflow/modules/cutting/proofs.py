"""Rational global upper bounds for arbitrary snapshots, independently checked without a solver.

Every feasible layout projects to the FULL set of eligible part/remnant assignment columns.
For ordinary glass, expanding each placed rectangle right/up by GAP gives non-overlapping
rectangles inside (L-2*TRIM+GAP)*(W-2*TRIM+GAP). Pair-incompatible cliques are also valid.
Tempered pieces have capacity one, not a physical area cap (the official ±2 tolerance matters).
The dual certificate bounds area only; it says nothing about secondary objectives.
"""

import itertools
import math
import time
from collections import defaultdict
from dataclasses import replace

from glassflow.contracts.cutting import (
    AreaCertificate,
    AreaProofReport,
    AssignmentColumn,
    DualInequality,
    SolveInput,
)
from glassflow.core.uow import canonical_hash

from .conversion import snapshot_from_input, to_assignment
from .domain import GAP_MM, TEMPERED_TOLERANCE_MM, TRIM_MM, Snapshot, ordinary_fits, oriented_size
from .eligibility import pair_reason
from .geometry import validate_plan
from .metrics import compute_metrics

RULES = {"schema": "assignment-relaxation-v2-strips", "trim_mm": TRIM_MM, "gap_mm": GAP_MM,
         "tempered_tolerance_mm": TEMPERED_TOLERANCE_MM, "premium_on_defect": False,
         "tempered_piece_capacity": 1}


def snapshot_hash(data: SolveInput):
    fields = data.model_dump(mode="json", exclude={"config"})
    fields["minimum_free_remnants"] = data.config.minimum_free_remnants
    return canonical_hash(fields)


def normalised(data):
    snapshot = snapshot_from_input(data)
    return Snapshot(snapshot.dataset_id, snapshot.materials,
        {rid: replace(r, status="available") if r.status == "reserved" and rid not in data.unavailable_remnant_ids else r
         for rid, r in snapshot.remnants.items()}, snapshot.parts, snapshot.part_order, snapshot.remnant_order)


def relaxed_fixed_remnants(data):
    return set(data.occupied_remnant_ids) | {p.remnant_id for p in data.locks
        if p.remnant_id != "NEW" and p.lock_kind != "none"}


def bound_snapshot(data):
    snapshot = normalised(data)
    fixed = relaxed_fixed_remnants(data)
    return Snapshot(snapshot.dataset_id, snapshot.materials,
        {rid: replace(r, status="available") if rid in fixed else r for rid, r in snapshot.remnants.items()},
        snapshot.parts, snapshot.part_order, snapshot.remnant_order)


def columns_for(data, snapshot):
    # Ignoring occupancy and locks is a relaxation. It must never exclude a
    # fixed covered part from the upper bound of the full original objective.
    unavailable = set(data.unavailable_remnant_ids) - relaxed_fixed_remnants(data)
    return [AssignmentColumn(part_id=pid, remnant_id=rid)
            for pid in snapshot.part_order for rid in snapshot.remnant_order
            if rid not in unavailable and snapshot.remnants[rid].status == "available"
            and pair_reason(snapshot, snapshot.parts[pid], snapshot.remnants[rid]) is None]


def pair_compatible(snapshot, a, b, rid):
    remnant = snapshot.remnants[rid]
    if snapshot.is_tempered(remnant.material_id):
        return False
    width, height = remnant.length_mm - 2 * TRIM_MM, remnant.width_mm - 2 * TRIM_MM
    p, q = snapshot.parts[a], snapshot.parts[b]
    for aw, ah in {(p.length_mm, p.width_mm), (p.width_mm, p.length_mm)}:
        for bw, bh in {(q.length_mm, q.width_mm), (q.width_mm, q.length_mm)}:
            if aw <= width and bw <= width and ah <= height and bh <= height and (
                aw + bw + GAP_MM <= width or ah + bh + GAP_MM <= height
            ):
                return True
    return False


def expected_coefficients(row, columns, snapshot):
    if row.kind == "part":
        if row.object_id not in snapshot.parts or row.rhs != 1:
            raise ValueError("Invalid part inequality")
        return {str(i): 1 for i, c in enumerate(columns) if c.part_id == row.object_id}
    if row.object_id not in snapshot.remnants:
        raise ValueError("Unknown remnant inequality")
    remnant = snapshot.remnants[row.object_id]
    selected = {str(i): c for i, c in enumerate(columns) if c.remnant_id == row.object_id}
    if row.kind == "tempered_piece":
        if not snapshot.is_tempered(remnant.material_id) or row.rhs != 1:
            raise ValueError("Invalid tempered inequality")
        return {i: 1 for i in selected}
    if row.kind == "expanded_area":
        if snapshot.is_tempered(remnant.material_id) or row.rhs != (
            remnant.length_mm - 2 * TRIM_MM + GAP_MM) * (remnant.width_mm - 2 * TRIM_MM + GAP_MM):
            raise ValueError("Invalid expanded-area inequality")
        return {i: (snapshot.parts[c.part_id].length_mm + GAP_MM) * (snapshot.parts[c.part_id].width_mm + GAP_MM)
                for i, c in selected.items()}
    if row.kind in {"strip_x", "strip_y"}:
        if snapshot.is_tempered(remnant.material_id):
            raise ValueError("Strip requires ordinary stock")
        size = (remnant.length_mm - 2 * TRIM_MM + GAP_MM, remnant.width_mm - 2 * TRIM_MM + GAP_MM)
        axis = 0 if row.kind == "strip_x" else 1
        if row.rhs != size[axis]:
            raise ValueError("Invalid projection capacity")
        coefficients = {}
        for i, column in selected.items():
            part = snapshot.parts[column.part_id]
            orientations = [oriented_size(part, rot) for rot in ordinary_fits(part, remnant)]
            if orientations and all(2 * (wh[1 - axis] + GAP_MM) > size[1 - axis] for wh in orientations):
                coefficients[i] = min(wh[axis] + GAP_MM for wh in orientations)
        return coefficients
    if row.kind == "clique":
        if row.rhs != 1 or not row.coefficients or any(v != 1 for v in row.coefficients.values()):
            raise ValueError("Invalid clique inequality")
        if not set(row.coefficients) <= set(selected):
            raise ValueError("Clique contains a foreign assignment")
        for a, b in itertools.combinations(row.coefficients, 2):
            if pair_compatible(snapshot, selected[a].part_id, selected[b].part_id, row.object_id):
                raise ValueError("Clique contains compatible parts")
        return {i: 1 for i in row.coefficients}
    raise ValueError("Unknown inequality")


def feasible_metrics(data, plan):
    """Check a complete coordinate witness against the actual captured commitments."""
    if plan.dataset_id != data.dataset_id:
        return None
    actual = normalised(data)
    unavailable = set(data.unavailable_remnant_ids)
    occupied = set(data.occupied_remnant_ids)
    locks = [to_assignment(p) for p in data.locks]
    report = validate_plan(actual, [to_assignment(p) for p in plan.placements],
        unavailable_remnant_ids=unavailable, occupied_remnant_ids=occupied, locks=locks)
    if not report.valid:
        return None
    metrics, free = compute_metrics(actual, report, plan.metrics.new_reasons, excluded_remnant_ids=occupied | unavailable)
    if len(free) < data.config.minimum_free_remnants:
        return None
    return metrics, free


def verify_certificate(data: SolveInput, certificate: AreaCertificate, plan=None):
    """Pure verifier: no SciPy/OR-Tools or trust in solver status, floats or supplied totals."""
    if (certificate.dataset_id != data.dataset_id or certificate.snapshot_sha256 != snapshot_hash(data)
            or certificate.rules_sha256 != canonical_hash(RULES)):
        raise ValueError("Certificate input/rules mismatch")
    snapshot = bound_snapshot(data)
    columns = columns_for(data, snapshot)
    if certificate.columns != columns:
        raise ValueError("Certificate assignment columns are incomplete or changed")
    lhs = [0] * len(columns)
    bound = 0
    material_bounds = defaultdict(int)
    for row in certificate.constraints:
        if row.coefficients != expected_coefficients(row, columns, snapshot):
            raise ValueError("Invalid inequality coefficients")
        value = row.dual_numerator * row.rhs
        bound += value
        material = (snapshot.parts[row.object_id].material_id if row.kind == "part"
                    else snapshot.remnants[row.object_id].material_id)
        material_bounds[material] += value
        for i, coefficient in row.coefficients.items():
            lhs[int(i)] += row.dual_numerator * coefficient
    if any(lhs[i] < snapshot.parts[c.part_id].area * certificate.denominator for i, c in enumerate(columns)):
        raise ValueError("Dual does not cover the objective")
    if bound != certificate.upper_bound_numerator_mm2:
        raise ValueError("Certificate bound total mismatch")
    feasible = None
    if plan is not None:
        # Bound relaxation may reopen fixed consumed pieces. This is NEVER
        # evidence that the old historical allocation can be newly executed.
        checked = feasible_metrics(data, plan)
        if checked is not None:
            feasible = checked[0].covered_area_mm2
            if feasible * certificate.denominator > bound:
                raise ValueError("Feasible plan exceeds certificate")
    return AreaProofReport(certificate_verified=True, snapshot_sha256=certificate.snapshot_sha256,
        objective=certificate.objective, upper_bound_numerator_mm2=bound, denominator=certificate.denominator,
        feasible_area_mm2=feasible, certified_area_optimal=feasible is not None and feasible * certificate.denominator == bound,
        absolute_gap_numerator_mm2=None if feasible is None else bound - feasible * certificate.denominator,
        bound_by_material_numerator_mm2=dict(material_bounds), scope_ru=(
            "Глобальная верхняя граница площади через ослабленную задачу назначений; не найденная раскладка. "
            "Закрепления, занятость фиксированных кусков и минимальное число свободных кусков могут быть ослаблены. "
            "Историческое изготовление не признаётся новым допустимым исполнением. "
            "Граница не удостоверяет целые заказы, стабильность или следующие лексикографические цели."))


def create_certificate(data: SolveInput, seconds=2.0, *, strips=False):
    """Bounded LP proposes rational duals. Only the independent exact checker can accept them."""
    snapshot = bound_snapshot(data)
    deadline = time.perf_counter() + max(.001, min(float(seconds), 60.0))
    columns = columns_for(data, snapshot)
    constraints = []
    by_remnant = defaultdict(list)
    for i, column in enumerate(columns):
        by_remnant[column.remnant_id].append(i)
    for pid in snapshot.part_order:
        co = {str(i): 1 for i, c in enumerate(columns) if c.part_id == pid}
        if co:
            constraints.append(DualInequality(kind="part", object_id=pid, coefficients=co, rhs=1, dual_numerator=0))
    for rid, indices in by_remnant.items():
        remnant = snapshot.remnants[rid]
        kind = "tempered_piece" if snapshot.is_tempered(remnant.material_id) else "expanded_area"
        rhs = 1 if kind == "tempered_piece" else (remnant.length_mm - 2 * TRIM_MM + GAP_MM) * (remnant.width_mm - 2 * TRIM_MM + GAP_MM)
        row = DualInequality(kind=kind, object_id=rid, coefficients={}, rhs=rhs, dual_numerator=0)
        row.coefficients = expected_coefficients(row, columns, snapshot)
        constraints.append(row)
        if strips and kind == "expanded_area":
            for direction, physical in (("strip_x", remnant.length_mm), ("strip_y", remnant.width_mm)):
                strip = DualInequality(kind=direction, object_id=rid, coefficients={},
                    rhs=physical - 2 * TRIM_MM + GAP_MM, dual_numerator=0)
                strip.coefficients = expected_coefficients(strip, columns, snapshot)
                if strip.coefficients:
                    constraints.append(strip)
        # All columns are present regardless of this budgeted tightening. Every
        # emitted clique is verified pair-by-pair later; missing cliques only weaken the bound.
        if kind != "tempered_piece" and len(indices) <= 80:
            seen = set()
            for start in indices[:16]:
                if time.perf_counter() >= deadline:
                    break
                group = [start]
                for i in indices:
                    if i != start and all(not pair_compatible(snapshot, columns[i].part_id, columns[j].part_id, rid)
                                          for j in group):
                        group.append(i)
                key = tuple(sorted(group))
                if len(group) > 1 and key not in seen:
                    seen.add(key)
                    constraints.append(DualInequality(kind="clique", object_id=rid,
                        coefficients={str(i): 1 for i in group}, rhs=1, dual_numerator=0))
    denominator = 1_000_000
    if columns:
        import numpy as np
        from scipy.optimize import linprog
        from scipy.sparse import lil_matrix

        matrix = lil_matrix((len(constraints), len(columns)))
        for k, row in enumerate(constraints):
            for i, value in row.coefficients.items():
                matrix[k, int(i)] = value
        result = linprog(-np.array([snapshot.parts[c.part_id].area for c in columns], dtype=float),
            A_ub=matrix.tocsr(), b_ub=np.array([r.rhs for r in constraints], dtype=float), bounds=(0, None),
            method="highs", options={"time_limit": max(.001, deadline - time.perf_counter())})
        if result.success:
            for row, dual in zip(constraints, result.ineqlin.marginals, strict=True):
                row.dual_numerator = max(0, math.ceil(-float(dual) * denominator))
        # A trivial eligible-part dual is always a valid fallback. Repair every
        # rounding/numerical deficit exactly through its part constraint.
        lhs = [0] * len(columns)
        for row in constraints:
            for i, value in row.coefficients.items():
                lhs[int(i)] += value * row.dual_numerator
        for row in constraints:
            if row.kind == "part":
                deficit = max(snapshot.parts[row.object_id].area * denominator - lhs[int(i)] for i in row.coefficients)
                row.dual_numerator += max(0, deficit)
    constraints = [r for r in constraints if r.dual_numerator]
    certificate = AreaCertificate(dataset_id=data.dataset_id, snapshot_sha256=snapshot_hash(data),
        rules_sha256=canonical_hash(RULES), denominator=denominator, columns=columns,
        constraints=constraints, upper_bound_numerator_mm2=sum(r.dual_numerator * r.rhs for r in constraints))
    verify_certificate(data, certificate)
    return certificate


def solve_area_proof(payload, context):
    data = SolveInput.model_validate(payload["cutting_snapshot"])
    if context is not None:
        context.progress("certificate_relaxation", 0, 1)
    certificate = create_certificate(data, seconds=payload["budget_seconds"], strips=True)
    return {"cutting_snapshot": payload["cutting_snapshot"], "certificate": certificate.model_dump(mode="json")}


def validate_area_proof(payload, result):
    try:
        data = SolveInput.model_validate(payload["cutting_snapshot"])
        if result["cutting_snapshot"] != payload["cutting_snapshot"]:
            return False
        return verify_certificate(data, AreaCertificate.model_validate(result["certificate"])).certificate_verified
    except (TypeError, ValueError, KeyError):
        return False


def certificate_cache_id(data):
    return canonical_hash({"snapshot": snapshot_hash(data), "rules": RULES})


def stored_certificate(session, data):
    from glassflow.core.models import ObjectRow

    entry = session.get(ObjectRow, (data.dataset_id, "cut_area_certificate", certificate_cache_id(data)))
    if entry is None:
        return None
    try:
        candidate = AreaCertificate.model_validate(entry.data)
        verify_certificate(data, candidate)
        return candidate
    except (ValueError, KeyError, TypeError):
        return None  # An invalid persisted bound cannot substitute for a fresh verified result.


def retain_certificate(session, data, certificate):
    from glassflow.core.models import ObjectRow

    dataset_id = data.dataset_id
    verify_certificate(data, certificate)
    identity = certificate_cache_id(data)
    entry = session.get(ObjectRow, (dataset_id, "cut_area_certificate", identity))
    if entry is None:
        session.add(ObjectRow(dataset_id=dataset_id, kind="cut_area_certificate", id=identity, version=1,
                              data=certificate.model_dump(mode="json")))
    else:
        previous = stored_certificate(session, data)
        if (previous is None or certificate.upper_bound_numerator_mm2 * previous.denominator
                < previous.upper_bound_numerator_mm2 * certificate.denominator):
            entry.data = certificate.model_dump(mode="json")
            entry.version += 1
        else:
            certificate = previous
    return certificate


def store_area_proof(session, dataset_id, result):
    data = SolveInput.model_validate(result["cutting_snapshot"])
    if data.dataset_id != dataset_id:
        raise ValueError("Proof dataset mismatch")
    certificate = retain_certificate(session, data, AreaCertificate.model_validate(result["certificate"]))
    return {"snapshot_sha256": certificate.snapshot_sha256, "upper_bound_numerator_mm2":
            certificate.upper_bound_numerator_mm2, "denominator": certificate.denominator}
