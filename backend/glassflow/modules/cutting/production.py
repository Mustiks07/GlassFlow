"""Explicit production profile and independent slicing replay; no equipment is guessed.

Contest margins/gaps are placement constraints. Only the operator's confirmed
profile defines modelled kerf. A slicing sequence is sufficient, not necessary,
for a geometric contest layout and never silently changes that layout.
"""

import time

from glassflow.contracts.cutting import CutOperation, ProductionProgram
from glassflow.core.uow import canonical_hash

from .domain import TEMPERED_TOLERANCE_MM


def input_hash(dataset_id, remnant, parts, placements, profile):
    return canonical_hash({"dataset_id": dataset_id, "remnant_id": remnant.remnant_id,
        "dimensions": [remnant.length_mm, remnant.width_mm], "version": remnant.version,
        "parts": sorted([(p.part_id, p.material_id, p.length_mm, p.width_mm) for p in parts.values()]),
        "placements": sorted([(p.part_id, p.remnant_id, p.x_mm, p.y_mm, p.rot) for p in placements]),
        "profile": profile.model_dump(mode="json")})


def part_rectangles(parts, placements, remnant_id):
    result = {}
    for placement in placements:
        if placement.remnant_id != remnant_id:
            continue
        p = parts[placement.part_id]
        w, h = (p.width_mm, p.length_mm) if placement.rot else (p.length_mm, p.width_mm)
        result[p.part_id] = (placement.x_mm, placement.y_mm, w, h)
    return result


def replay_program(program, remnant, parts, placements, *, tempered=False):
    """Rebuild geometry from cuts. Supplied child coordinates/totals are never trusted."""
    if (program.status != "certified_sequence" or program.remnant_id != remnant.remnant_id
            or program.remnant_version != remnant.version or program.input_sha256 != input_hash(
                program.dataset_id, remnant, parts, placements, program.profile)):
        raise ValueError("Программа не соответствует версии куска, фактическим деталям или профилю.")
    expected = part_rectangles(parts, placements, remnant.remnant_id)
    if not expected:
        raise ValueError("На куске нет подтверждаемых деталей.")
    if any(parts[pid].material_id != remnant.material_id or (parts[pid].premium and remnant.defect) for pid in expected):
        raise ValueError("Материал или требование качества детали не соответствует исходному куску.")
    if tempered and program.operations:
        raise ValueError("Закалённое стекло нельзя резать.")
    leaves = {"root": (0, 0, remnant.length_mm, remnant.width_mm)}
    seen = {"root"}
    loss_area = 0
    for operation in program.operations:
        if (operation.input_node not in leaves or operation.first_node in seen or operation.second_node in seen
                or operation.first_node == operation.second_node):
            raise ValueError("Неизвестный/повторно использованный вход или ID операции.")
        x, y, w, h = leaves.pop(operation.input_node)
        k = program.profile.kerf_mm
        c = operation.coordinate_mm
        if operation.axis == "x":
            if not x < c < x + w - k:
                raise ValueError("Вертикальный рез должен быть строго внутри существующего куска.")
            first, second = (x, y, c - x, h), (c + k, y, x + w - c - k, h)
            loss_area += k * h
        else:
            if not y < c < y + h - k:
                raise ValueError("Горизонтальный рез должен быть строго внутри существующего куска.")
            first, second = (x, y, w, c - y), (x, c + k, w, y + h - c - k)
            loss_area += k * w
        leaves[operation.first_node], leaves[operation.second_node] = first, second
        seen.update((operation.first_node, operation.second_node))
    if set(program.part_leaf_ids) != set(expected) or len(set(program.part_leaf_ids.values())) != len(expected):
        raise ValueError("Каждая фактическая деталь должна соответствовать ровно одному выходу программы.")
    if tempered:
        # The official ±2 whole-piece tolerance is not a physical trimming operation.
        if len(expected) != 1 or program.part_leaf_ids != {next(iter(expected)): "root"}:
            raise ValueError("Закалённый кусок может быть только одним целым изделием.")
        _, _, w, h = next(iter(expected.values()))
        if abs(w - remnant.length_mm) > TEMPERED_TOLERANCE_MM or abs(h - remnant.width_mm) > TEMPERED_TOLERANCE_MM:
            raise ValueError("Целое закалённое изделие не соответствует размерному допуску.")
        part_area = remnant.length_mm * remnant.width_mm
    else:
        for pid, leaf_id in program.part_leaf_ids.items():
            if leaves.get(leaf_id) != expected[pid]:
                raise ValueError("Размеры/координаты изготовленной детали не совпадают с выходом программы.")
        part_area = sum(w * h for _, _, w, h in expected.values())
    offcuts = {name: rect for name, rect in leaves.items() if name not in program.part_leaf_ids.values()}
    offcut_area = sum(w * h for _, _, w, h in offcuts.values())
    if part_area + offcut_area + loss_area != remnant.length_mm * remnant.width_mm:
        raise ValueError("Программа не сохраняет физический баланс родителя.")
    return {"sequence_verified": True, "part_leaf_ids": program.part_leaf_ids,
        "offcuts": {name: {"x_mm": x, "y_mm": y, "length_mm": w, "width_mm": h}
                    for name, (x, y, w, h) in offcuts.items()},
        "parent_area_mm2": remnant.length_mm * remnant.width_mm, "manufactured_physical_area_mm2": part_area,
        "planned_offcut_area_mm2": offcut_area, "modelled_kerf_area_mm2": loss_area,
        "physical_execution_confirmed": False}


def build_program(dataset_id, remnant, parts, placements, profile, *, tempered=False):
    expected = part_rectangles(parts, placements, remnant.remnant_id)
    operations, part_leaves = [], {}
    counter = 0
    deadline = time.perf_counter() + 1.0

    def split(node, rect, group, depth=0):
        nonlocal counter
        if not group:
            return True
        if depth > 300 or counter > 25000 or time.perf_counter() >= deadline:
            return False
        if len(group) == 1:
            pid = next(iter(group))
            if group[pid] == rect:
                part_leaves[pid] = node
                return True
        x, y, w, h = rect
        k = profile.kerf_mm
        for axis in ("x", "y"):
            index, dimension, low, high = (0, 2, x, x + w) if axis == "x" else (1, 3, y, y + h)
            candidates = sorted({r[index] + r[dimension] for r in group.values()} |
                                {r[index] - k for r in group.values()})
            for c in candidates:
                if not low < c < high - k:
                    continue
                first = {pid: r for pid, r in group.items() if r[index] + r[dimension] <= c}
                second = {pid: r for pid, r in group.items() if r[index] >= c + k}
                if len(first) + len(second) != len(group):
                    continue
                counter += 1
                a, b = f"n{counter}a", f"n{counter}b"
                first_rect, second_rect = ((x, y, c - x, h), (c + k, y, high - c - k, h)) if axis == "x" else (
                    (x, y, w, c - y), (x, c + k, w, high - c - k))
                checkpoint = len(operations)
                old_leaves = dict(part_leaves)
                operations.append(CutOperation(input_node=node, axis=axis, coordinate_mm=c, first_node=a, second_node=b))
                if split(a, first_rect, first, depth + 1) and split(b, second_rect, second, depth + 1):
                    return True
                del operations[checkpoint:]
                part_leaves.clear()
                part_leaves.update(old_leaves)
        return False

    if tempered:
        valid = len(expected) == 1
        if valid:
            part_leaves[next(iter(expected))] = "root"
    else:
        valid = bool(expected) and split("root", (0, 0, remnant.length_mm, remnant.width_mm), expected)
    program = ProductionProgram(dataset_id=dataset_id, remnant_id=remnant.remnant_id, remnant_version=remnant.version,
        input_sha256=input_hash(dataset_id, remnant, parts, placements, profile), profile=profile,
        status="certified_sequence" if valid else "not_certified", operations=operations if valid else [],
        part_leaf_ids=part_leaves if valid else {}, reasons_ru=[] if valid else [
            "Для этой геометрии и подтверждённого профиля последовательность гильотинных резов не найдена; "
            "это не доказывает невозможность на другом оборудовании. Официальный геометрический план не изменён."])
    if valid:
        replay_program(program, remnant, parts, placements, tempered=tempered)
    return program


def production_alternative(snapshot, placements, remnant_id, profile):
    """Separate bounded geometric proposal, never a rewrite of actual execution."""
    from .conversion import to_placement
    from .domain import GAP_MM, TRIM_MM, Assignment
    from .geometry import validate_plan
    from .packing import HEURISTICS, SPLITS, GuillotineBin, Item

    parent = snapshot.remnants[remnant_id]
    if snapshot.is_tempered(parent.material_id):
        return None
    deadline = time.perf_counter() + 2.0
    group = [p for p in snapshot.parts.values() if any(a.part_id == p.part_id and a.remnant_id == remnant_id for a in placements)]
    margin = max(TRIM_MM, profile.kerf_mm + 1)
    extra = max(0, profile.kerf_mm - GAP_MM)
    width, height = parent.length_mm - 2 * (margin - TRIM_MM), parent.width_mm - 2 * (margin - TRIM_MM)
    if width <= 2 * TRIM_MM or height <= 2 * TRIM_MM:
        return None
    for order in (sorted(group, key=lambda p: (-p.area, p.part_id)),
                  sorted(group, key=lambda p: (-max(p.length_mm, p.width_mm), p.part_id))):
        for heuristic in HEURISTICS:
            for split in SPLITS:
                if time.perf_counter() >= deadline:
                    return None
                bin_ = GuillotineBin(width, height, heuristic, split)
                for index, part in enumerate(order):
                    if not bin_.insert(Item(index, part.length_mm + extra, part.width_mm + extra)):
                        break
                if len(bin_.placed) != len(order):
                    continue
                changes = {order[i].part_id: Assignment(order[i].part_id, remnant_id,
                    x + margin - TRIM_MM, y + margin - TRIM_MM, rot) for i, x, y, rot in bin_.placed}
                candidate = [changes.get(a.part_id, a) for a in placements]
                if not validate_plan(snapshot, candidate).valid:
                    continue
                program = build_program(snapshot.dataset_id, parent, snapshot.parts, candidate, profile)
                if program.status != "certified_sequence":
                    continue
                from glassflow.contracts.cutting import ProductionLayoutAlternative
                return ProductionLayoutAlternative(placements=[to_placement(a) for a in candidate], program=program,
                    changed_part_ids=[a.part_id for a, before in zip(candidate, placements, strict=True) if a != before],
                    explanation_ru="Отдельное предложение перестроить размещения на том же куске под подтверждённый профиль. "
                    "Площадь и состав деталей сохранены. Это план, а не выполненные резы; оператор должен отдельно записать фактическое исполнение.")
    return None
