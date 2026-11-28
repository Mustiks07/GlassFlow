"""Auditable opt-in research operators. All published incumbents pass the runtime witness checker."""
from __future__ import annotations

import time
from collections import Counter, defaultdict

import networkx as nx
from ortools.sat.python import cp_model

from glassflow.contracts.cutting import Placement
from glassflow.modules.cutting.domain import GAP_MM, NEW, TRIM_MM, ordinary_fits, oriented_size
from glassflow.modules.cutting.eligibility import pair_reason
from glassflow.modules.cutting.engine import input_hash
from glassflow.modules.cutting.geometry import tempered_orientation_ok
from glassflow.modules.cutting.proofs import normalised
from glassflow.modules.cutting.scenarios import canonical_candidate

OK = (cp_model.OPTIMAL, cp_model.FEASIBLE)


class Study:
    def __init__(self, data, baseline):
        self.data = data
        self.input_hash = input_hash(data)
        if not self.same_origin(baseline):
            raise ValueError("Experimental baseline does not belong to the captured input and quota")
        self.snap = normalised(data)
        self.best = canonical_candidate(data, baseline)
        if self.best is None:
            raise ValueError("The experiment requires a complete feasible baseline")
        self.locks = {p.part_id: p for p in data.locks if p.lock_kind != "none"}
        self.occupied = set(data.occupied_remnant_ids) | set(data.unavailable_remnant_ids)
        self.available = {rid for rid, r in self.snap.remnants.items()
                          if rid not in self.occupied and r.status == "available"}
        self.original = {rid for rid in self.available if self.snap.remnants[rid].original}
        self.eligible = {pid: [rid for rid in sorted(self.available)
            if pair_reason(self.snap, part, self.snap.remnants[rid]) is None
            and (pid not in self.locks or self.locks[pid].remnant_id == rid)]
            for pid, part in self.snap.parts.items()}
        self.stats = Counter()
        self.trajectory = []
        self.on_improvement = None
        self.pool = defaultdict(set)
        self.started = time.monotonic()
        self.observe(self.best, "baseline")

    def same_origin(self, plan):
        return (plan.evidence.get("input_sha256") == self.input_hash and plan.config is not None
                and plan.config.minimum_free_remnants == self.data.config.minimum_free_remnants)

    def observe(self, plan, stage):
        if not self.same_origin(plan):
            self.stats["foreign_donors"] += 1
            return False
        checked = canonical_candidate(self.data, plan)
        if checked is None:
            self.stats["invalid_candidates"] += 1
            return False
        groups = defaultdict(list)
        for row in checked.placements:
            if row.remnant_id != NEW:
                groups[row.remnant_id].append((row.part_id, row.x_mm, row.y_mm, row.rot))
        for rid, rows in groups.items():
            self.pool[rid].add(tuple(sorted(rows)))
        def key(candidate):
            return candidate.metrics.covered_area_mm2, candidate.metrics.fully_covered_orders
        if not self.trajectory or key(checked) > key(self.best):
            self.best = checked
            self.trajectory.append((round(time.monotonic() - self.started, 6), stage, *key(checked)))
            if self.on_improvement is not None:
                self.on_improvement(checked, stage)
            return True
        return False

    def rows(self):
        return {p.part_id: p for p in self.best.placements}

    def commit_window(self, inside, proposal, stage):
        old = self.rows()
        for pid in inside:
            old[pid] = proposal.get(pid, Placement(part_id=pid, remnant_id=NEW))
        new = self.best.model_copy(update={"placements": [old[pid] for pid in self.snap.part_order]})
        return self.observe(new, stage)

    def run_model(self, model, deadline, label):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            self.stats[label + "_UNKNOWN"] += 1
            return None, cp_model.UNKNOWN
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = remaining
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = self.data.config.seed
        status = solver.solve(model)
        self.stats[label + "_" + solver.status_name(status)] += 1
        return solver, status

    def orientations(self, pid, rid):
        r, p = self.snap.remnants[rid], self.snap.parts[pid]
        if self.snap.is_tempered(p.material_id):
            choices = [rot for rot in (0, 1) if tempered_orientation_ok(p, r, rot)]
        else:
            choices = ordinary_fits(p, r)
        lock = self.locks.get(pid)
        if lock and lock.lock_kind == "placement" and lock.rot is not None:
            choices = [rot for rot in choices if rot == lock.rot]
        return choices

    def coordinates(self, model, rid, pids, chosen, *, hints):
        """A complete single-sheet disjunction; each chosen part has exactly one legal orientation."""
        remnant = self.snap.remnants[rid]
        old = self.rows()
        x_intervals, y_intervals, positions = [], [], {}
        tempered = self.snap.is_tempered(remnant.material_id)
        for pid in pids:
            rotations = []
            for rot in self.orientations(pid, rid):
                b = model.new_bool_var("rotation")
                rotations.append(b)
                width, height = oriented_size(self.snap.parts[pid], rot)
                if tempered:
                    x = y = 0
                else:
                    x = model.new_int_var(TRIM_MM, remnant.length_mm - TRIM_MM - width, "x")
                    y = model.new_int_var(TRIM_MM, remnant.width_mm - TRIM_MM - height, "y")
                    lock = self.locks.get(pid)
                    if lock and lock.lock_kind == "placement":
                        model.add(x == lock.x_mm).only_enforce_if(b)
                        model.add(y == lock.y_mm).only_enforce_if(b)
                    x_intervals.append(model.new_optional_fixed_size_interval_var(x, width + GAP_MM, b, "ix"))
                    y_intervals.append(model.new_optional_fixed_size_interval_var(y, height + GAP_MM, b, "iy"))
                positions[pid, rid, rot] = (b, x, y)
                if hints:
                    match = old[pid].remnant_id == rid and old[pid].rot == rot
                    model.add_hint(b, int(match))
                    if match and not tempered:
                        model.add_hint(x, old[pid].x_mm)
                        model.add_hint(y, old[pid].y_mm)
            model.add(sum(rotations) == chosen[pid, rid])
        if tempered:
            model.add(sum(chosen[pid, rid] for pid in pids) <= 1)
        elif x_intervals:
            model.add_no_overlap_2d(x_intervals, y_intervals)
        return positions

    def selected_placements(self, solver, positions):
        return {pid: Placement(part_id=pid, remnant_id=rid, x_mm=solver.value(x), y_mm=solver.value(y),
            rot=rot, lock_kind=self.locks[pid].lock_kind if pid in self.locks else "none")
            for (pid, rid, rot), (flag, x, y) in positions.items() if solver.value(flag)}

    def model_window(self, pieces, inside, *, geometry, hints):
        old = self.rows()
        model = cp_model.CpModel()
        chosen, positions, used = {}, {}, {}
        for rid in sorted(pieces):
            local = sorted(pid for pid in inside if rid in self.eligible[pid])
            for pid in local:
                flag = chosen[pid, rid] = model.new_bool_var("assignment")
                if hints:
                    model.add_hint(flag, int(old[pid].remnant_id == rid))
            if not local:
                continue
            flags = [chosen[pid, rid] for pid in local]
            used[rid] = model.new_bool_var("uses_piece")
            model.add_max_equality(used[rid], flags)
            r = self.snap.remnants[rid]
            if self.snap.is_tempered(r.material_id):
                model.add(sum(flags) <= 1)
            else:
                model.add(sum((self.snap.parts[pid].length_mm + GAP_MM) * (self.snap.parts[pid].width_mm + GAP_MM)
                    * chosen[pid, rid] for pid in local) <= (r.length_mm - 2*TRIM_MM + GAP_MM) *
                          (r.width_mm - 2*TRIM_MM + GAP_MM))
            if geometry:
                positions.update(self.coordinates(model, rid, local, chosen, hints=hints))
        presence = {pid: sum(chosen[pid, r] for r in pieces if (pid, r) in chosen) for pid in inside}
        for pid, covered in presence.items():
            model.add(covered <= 1)
            if pid in self.locks:
                model.add(covered == 1)
        frozen_stock = {p.remnant_id for p in old.values() if p.part_id not in inside}
        capacity = len(self.original - frozen_stock) - self.data.config.minimum_free_remnants
        model.add(sum(flag for rid, flag in used.items() if rid in self.original) <= capacity)
        self.objective(model, presence, old)
        return model, chosen, positions

    def objective(self, model, presence, old):
        orders = defaultdict(list)
        for pid, part in self.snap.parts.items():
            orders[part.order_id].append(presence.get(pid, int(old[pid].remnant_id != NEW)))
        complete = []
        for flags in orders.values():
            full = model.new_bool_var("complete")
            for flag in flags:
                model.add(full <= flag)
            complete.append(full)
        area = sum(self.snap.parts[pid].area * flag for pid, flag in presence.items())
        model.maximize(area * (len(complete) + 1) + sum(complete))

    def h01(self, deadline, max_pieces=5, max_parts=18):
        """An assignment master explores each connected component or bounded local subcomponent."""
        graph = nx.Graph()
        for pid, rids in self.eligible.items():
            for rid in rids:
                graph.add_edge(("p", pid), ("r", rid))
        for comp in sorted(nx.connected_components(graph), key=lambda group: sorted(group)):
            pieces = sorted(x for kind, x in comp if kind == "r")
            parts = {x for kind, x in comp if kind == "p"}
            for start in range(0, len(pieces), max_pieces):
                window = set(pieces[start:start + max_pieces])
                old = self.rows()
                resident = {pid for pid, row in old.items() if row.remnant_id in window}
                extras = sorted((pid for pid in parts if old[pid].remnant_id == NEW and window.intersection(self.eligible[pid])),
                                key=lambda pid: (-self.snap.parts[pid].area, pid))
                if len(resident) > max_parts or time.monotonic() >= deadline:
                    continue
                inside = resident | set(extras[:max_parts - len(resident)])
                model, chosen, _ = self.model_window(window, inside, geometry=False, hints=False)
                while time.monotonic() < deadline:
                    solver, status = self.run_model(model, deadline, "h01_master")
                    if status not in OK:
                        break
                    picked = defaultdict(list)
                    for (pid, rid), flag in chosen.items():
                        if solver.value(flag):
                            picked[rid].append(pid)
                    proposal = {}
                    for rid, pids in picked.items():
                        oracle = cp_model.CpModel()
                        coords = self.coordinates(oracle, rid, pids, {(pid, rid): 1 for pid in pids}, hints=False)
                        witness, status = self.run_model(oracle, deadline, "h01_oracle")
                        if status == cp_model.INFEASIBLE:
                            model.add(sum(chosen[pid, rid] for pid in pids) <= len(pids) - 1)
                            self.stats["proven_subset_cuts"] += 1
                            break
                        if status not in OK:
                            return  # UNKNOWN/MODEL_INVALID never creates a cut.
                        proposal.update(self.selected_placements(witness, coords))
                    else:
                        self.commit_window(inside, proposal, "H01")
                        break

    def h02(self, deadline, *, hops=2, hints=True, max_pieces=5, max_parts=18):
        targets = sorted((p.part_id for p in self.best.placements if p.remnant_id == NEW),
                         key=lambda pid: (-self.snap.parts[pid].area, pid))
        for target in targets:
            if time.monotonic() >= deadline:
                return
            old = self.rows()
            if old[target].remnant_id != NEW:
                continue
            homes = self.eligible[target]
            # Keep space for blocker-specific homes even if the target itself fits many sheets.
            root_count = max(1, max_pieces // 2)
            for offset in range(0, len(homes), root_count):
                if time.monotonic() >= deadline or self.rows()[target].remnant_id != NEW:
                    break
                old = self.rows()
                pieces = set(homes[offset:offset + root_count])
                frontier = set(pieces)
                used = {p.remnant_id for p in old.values()}
                for depth in range(hops):
                    blockers = [pid for pid, row in old.items() if row.remnant_id in frontier and pid not in self.locks]
                    alternates = {rid for pid in blockers for rid in self.eligible[pid]} - pieces
                    ordered = sorted(alternates, key=lambda rid: (rid in homes, rid in used, rid))
                    slots = max_pieces - len(pieces)
                    take = slots if depth + 1 == hops else (slots + 1) // 2
                    frontier = set(ordered[:take])
                    if not frontier:
                        break
                    pieces.update(frontier)
                inside = {pid for pid, row in old.items() if row.remnant_id in pieces} | {target}
                if len(inside) > max_parts:
                    continue
                self.stats["h02_blocker_only_homes"] += len(pieces - set(homes))
                model, _, coords = self.model_window(pieces, inside, geometry=True, hints=hints)
                solver, status = self.run_model(model, deadline, "h02_window")
                if status in OK:
                    self.commit_window(inside, self.selected_placements(solver, coords), "H02")

    def exchange(self, deadline, *, deletion=True):
        """Global master chooses at most one coordinate pattern per piece and optionally removes unlocked rows."""
        model = cp_model.CpModel()
        old = self.rows()
        presence, flags, outputs, uses = defaultdict(list), defaultdict(list), [], {}
        for rid, patterns in sorted(self.pool.items()):
            for pattern in sorted(patterns, key=repr):
                chosen = model.new_bool_var("pattern")
                flags[rid].append(chosen)
                retained = []
                for pid, x, y, rot in pattern:
                    lock = self.locks.get(pid)
                    if deletion and lock is None and rid not in self.occupied:
                        include = model.new_bool_var("retain")
                        model.add(include <= chosen)
                    else:
                        include = chosen
                    retained.append(include)
                    presence[pid].append(include)
                    outputs.append((include, Placement(part_id=pid, remnant_id=rid, x_mm=x, y_mm=y, rot=rot,
                        lock_kind=lock.lock_kind if lock else "none")))
                model.add(sum(retained) >= chosen)
            model.add(sum(flags[rid]) <= 1)
            uses[rid] = sum(flags[rid])
        cover = {pid: sum(presence[pid]) for pid in old}
        for pid, flag in cover.items():
            model.add(flag <= 1)
            if pid in self.locks:
                model.add(flag == 1)
        model.add(sum(v for rid, v in uses.items() if rid in self.original)
                  <= len(self.original) - self.data.config.minimum_free_remnants)
        self.objective(model, cover, old)
        solver, status = self.run_model(model, deadline, "pattern_master")
        if status in OK:
            self.commit_window(set(old), {p.part_id: p for flag, p in outputs if solver.value(flag)}, "H03")
