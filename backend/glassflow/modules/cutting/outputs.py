"""Independent physical-output checks. This module never creates inventory or commits.

The residual area is explicitly *unclassified remainder*, not measured kerf or profit.
Only operator-recorded execution confirmed through U06 is evidence of manufactured parts.
"""

from dataclasses import replace

from pydantic import Field
from sqlalchemy import select

from glassflow.contracts.cutting import ChildRemnant, ChildRemnantsRequest, Placement
from glassflow.core.models import MaterialUseRow, ObjectRow

from .conversion import to_assignment
from .domain import PartSpec, Snapshot
from .geometry import validate_plan


def overlaps(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def physically_used_remnants(service, data):
    """A parent with observed cuts is used even if no finished part is assigned to it."""
    used = {p["remnant_id"] for p in data["actual_plan"]["placements"] if p["remnant_id"] != "NEW"}
    scope = data["scope"]
    for rid in scope["remnant_versions"]:
        row = service._remnant_row(scope["dataset_id"], rid)
        if any(p.data.get("completed_operations", {}).get(rid, 0) > 0 for p in service._production_progress(row)):
            used.add(rid)
    return used


def confirmed_rectangles(service, parent, execution_ref, execution_version):
    """Return actual rectangles for this parent, or reject stale/foreign/unconfirmed execution."""
    from .service import CuttingError

    if not service._child_verified(parent):
        raise CuttingError(409, "CHILD_LINEAGE_UNVERIFIED", "Происхождение исходного материала требует проверки.")
    if service._has_recovery_hold(parent):
        raise CuttingError(409, "RECOVERY_HOLD", "Подтверждение выходов требует разрешения события изменения материала.")
    session = service.session
    execution = session.get(ObjectRow, (parent.dataset_id, "cut_execution", execution_ref))
    usage = session.scalar(select(MaterialUseRow).where(
        MaterialUseRow.dataset_id == parent.dataset_id,
        MaterialUseRow.execution_ref == execution_ref,
        MaterialUseRow.execution_version == execution_version))
    if execution is None or execution.version != execution_version or usage is None:
        raise CuttingError(409, "EXECUTION_NOT_CONFIRMED",
                           "Нужно подтверждённое фактическое исполнение с неизменяемым учётом расхода.")
    return recorded_rectangles(service, parent, execution.data), usage.source_event_ref


class ConfirmedOutputRecord(ChildRemnantsRequest):
    """Internal canonical final set may contain zero reusable pieces (all remainder is unclassified)."""
    children: list[ChildRemnant] = Field(min_length=0)


def recorded_rectangles(service, parent, data):
    """Geometry helper for U06's already assessed execution, inside its caller transaction."""
    from .service import CuttingError

    scope = data["scope"]
    if parent.remnant_id not in scope["remnant_versions"]:
        raise CuttingError(409, "EXECUTION_PARENT_MISMATCH", "Исполнение не относится к этому исходному куску.")
    live = service.load_snapshot(parent.dataset_id)
    # Consumed dimensions cannot be changed. Availability is ignored ONLY for replay
    # of the immutable confirmed execution, never for future selection/reservation.
    stock = {rid: replace(live.remnants[rid], status="available") for rid in scope["remnant_versions"]}
    parts = {p["part_id"]: PartSpec(p["part_id"], p["order_id"], p["material_id"],
             p["dimensions"]["length_mm"], p["dimensions"]["width_mm"], p["premium"])
             for p in data["parts"]}
    assignments = [to_assignment(Placement.model_validate(p)) for p in data["actual_plan"]["placements"]]
    snapshot = Snapshot(parent.dataset_id, live.materials, stock, parts)
    report = validate_plan(snapshot, assignments)
    if not report.valid:
        raise CuttingError(409, "EXECUTION_GEOMETRY_INVALID", "Геометрия подтверждённого исполнения не прошла проверку.")
    if snapshot.is_tempered(parent.material_id):
        return [(0, 0, parent.length_mm, parent.width_mm)]
    result = []
    for placement in assignments:
        if placement.remnant_id != parent.remnant_id:
            continue
        part = parts[placement.part_id]
        width, height = ((part.width_mm, part.length_mm) if placement.rot else (part.length_mm, part.width_mm))
        result.append((placement.x_mm, placement.y_mm, width, height))
    return result


def validate_outputs(length, width, children, manufactured):
    """Physical rectangles can touch, but cannot overlap. No contest margin/kerf is invented."""
    from .service import CuttingError

    child_area = sum(c.dimensions.length_mm * c.dimensions.width_mm for c in children)
    manufactured_area = sum(w * h for _, _, w, h in manufactured)
    if child_area + manufactured_area > length * width:
        raise CuttingError(422, "MATERIAL_BALANCE_EXCEEDED", "Детали и дочерние остатки превышают площадь родителя.")
    rectangles = list(manufactured)
    for child in children:
        w, h = child.dimensions.length_mm, child.dimensions.width_mm
        if w > length or h > width:
            raise CuttingError(422, "CHILD_TOO_LARGE", "Габариты дочернего куска превышают исходный.")
        if child.x_mm is None or child.y_mm is None:
            continue
        rectangle = child.x_mm, child.y_mm, w, h
        if child.x_mm + w > length or child.y_mm + h > width:
            raise CuttingError(422, "CHILD_OUT_OF_BOUNDS", "Дочерний кусок выходит за границы родителя.")
        if any(overlaps(rectangle, other) for other in rectangles):
            raise CuttingError(422, "OUTPUT_OVERLAP", "Дочерние остатки пересекаются между собой или с изготовленными деталями.")
        rectangles.append(rectangle)
    return {"parent_area_mm2": length * width, "manufactured_area_mm2": manufactured_area,
            "children_area_mm2": child_area,
            "unclassified_remainder_mm2": length * width - manufactured_area - child_area}
