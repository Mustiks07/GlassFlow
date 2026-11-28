"""Synthetic study geometries. Geometry randomness is independent of naming, row order and search seed."""
import hashlib
import json
import random
from decimal import Decimal

import networkx as nx

from glassflow.contracts.cutting import Placement, SolverConfig
from glassflow.modules.cutting.conversion import input_from_snapshot
from glassflow.modules.cutting.domain import MaterialSpec, PartSpec, RemnantSpec, Snapshot

SEEDS = (1709, 1987, 2683, 3121)
FAMILIES = ("dense", "blockers", "premium", "tempered", "quota")


def instance(family, geometry_seed, solver_seed=17, permutation_seed=8811):
    rng = random.Random(geometry_seed)
    stocks, parts, locks, occupied, excluded = [], [], [], [], []
    quota = 0

    def stock(length, width, mat="clear-4", defect=False, original=True):
        stocks.append((length, width, mat, defect, original))
        return len(stocks) - 1

    def part(length, width, group, mat="clear-4", premium=False):
        parts.append((length, width, group, mat, premium))
        return len(parts) - 1

    if family == "dense":
        side = rng.randint(48, 73)
        for _ in range(4):
            stock(side + rng.randint(1, 20), side + rng.randint(2, 20))
        for i in range(17):
            part(rng.randrange(14, side - 3), rng.randrange(13, side // 2 + 1), i // 3)
    elif family == "blockers":
        for i in range(4):
            side = rng.randrange(30, 48)
            length = rng.randrange(2 * side + 1, 3 * side + 1)
            stock(length + 10, side + 10)
            stock(side + 10, side + 10)
            part(side, side, i)
            part(length, rng.randrange(9, side // 2 + 1), i)
            part(side // 2, side // 2, i + 4)
    elif family == "premium":
        for i in range(7):
            mat = "mirror-4" if i < 3 else "clear-4"
            stock(rng.randrange(40, 68), rng.randrange(35, 60), mat, defect=i % 3 != 0)
        for i in range(20):
            mat = "mirror-4" if i % 3 == 0 else "clear-4"
            part(rng.randrange(19, 44), rng.randrange(13, 33), i % 7, mat, premium=i % 4 != 0)
    elif family == "tempered":
        for i in range(6):
            length, width = rng.randrange(50, 93), rng.randrange(28, 46)
            rid = stock(length, width, "temp-6")
            pid = part(width - 1, length + 2, i, "temp-6")
            part(length + 2, width + 2, i + 3, "temp-6")
            if i in (0, 1):
                locks.append((pid, rid, "placement" if i == 0 else "assignment", i == 0))
            if i == 0:
                occupied.append(rid)
            if i == 2:
                excluded.append(rid)
        for i in range(3):
            stock(55 + rng.randrange(18), 50 + rng.randrange(12))
            part(rng.randrange(21, 41), rng.randrange(18, 27), i)
        quota = 1
    elif family == "quota":
        quota = 4
        for i in range(8):
            stock(51 + rng.randrange(25), 43 + rng.randrange(24),
                  "mirror-4" if i % 2 else "clear-4", original=i < 7)
        for i in range(18):
            part(rng.randrange(23, 55), rng.randrange(19, 40), i // 3,
                 "mirror-4" if i % 2 else "clear-4")
    else:
        raise ValueError(family)
    permutation = random.Random(permutation_seed)
    def labels(n, prefix):
        suffix = permutation.sample(range(10000, 90000), n)
        return [f"{prefix}-{v}" for v in suffix]
    rids, pids = labels(len(stocks), "R"), labels(len(parts), "P")
    orders = labels(max(p[2] for p in parts) + 1, "O")
    remnants = {rids[i]: RemnantSpec(rids[i], mid, length, width, defect, status="reserved" if i in occupied + excluded else "available",
        original=original) for i, (length, width, mid, defect, original) in enumerate(stocks)}
    details = {pids[i]: PartSpec(pids[i], orders[group], mid, length, width, premium)
               for i, (length, width, group, mid, premium) in enumerate(parts)}
    materials = {mid: MaterialSpec(mid, mid == "temp-6", Decimal(value), mid, 6 if mid == "temp-6" else 4)
                 for mid, value in (("clear-4", "6000"), ("mirror-4", "9000"), ("temp-6", "12000"))}
    remnant_order, part_order = rids.copy(), pids.copy()
    permutation.shuffle(remnant_order)
    permutation.shuffle(part_order)
    snap = Snapshot(f"study-{family}-{geometry_seed}", materials, remnants, details, part_order, remnant_order)
    return input_from_snapshot(snap, config=SolverConfig(profile="standard", seed=solver_seed, time_limit_seconds=20,
        minimum_free_remnants=quota, workers=1), occupied_remnant_ids=[rids[i] for i in occupied],
        unavailable_remnant_ids=[rids[i] for i in excluded], locks=[
            Placement(part_id=pids[p], remnant_id=rids[r], lock_kind=kind, x_mm=0 if fixed else None,
                      y_mm=0 if fixed else None, rot=1 if fixed else None) for p, r, kind, fixed in locks])


def geometry_digest(data):
    graph = nx.Graph()
    def node(kind, identifier, attributes):
        graph.add_node((kind, identifier), label=json.dumps((kind, attributes), sort_keys=True))
    for r in data.remnants:
        node("r", r.remnant_id, (r.material_id, r.dimensions.length_mm, r.dimensions.width_mm, r.defect,
            r.original, r.status, r.remnant_id in data.occupied_remnant_ids, r.remnant_id in data.unavailable_remnant_ids))
    for p in data.parts:
        node("p", p.part_id, (p.material_id, p.dimensions.length_mm, p.dimensions.width_mm, p.premium))
        node("o", p.order_id, ())
        graph.add_edge(("p", p.part_id), ("o", p.order_id), label="order")
    for lock in data.locks:
        graph.add_edge(("p", lock.part_id), ("r", lock.remnant_id),
            label=json.dumps((lock.lock_kind, lock.x_mm, lock.y_mm, lock.rot)))
    structural = nx.weisfeiler_lehman_graph_hash(graph, edge_attr="label", node_attr="label", iterations=5)
    return hashlib.sha256(f"{data.config.minimum_free_remnants}/{structural}".encode()).hexdigest()
