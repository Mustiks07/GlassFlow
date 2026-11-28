"""H1 frozen paired experiment. Research only; production never imports this module."""

import argparse
import hashlib
import importlib.util
import itertools
import json
import os
import platform
import queue
import random
import statistics
import subprocess
import sys
import threading
import time
from decimal import Decimal
from pathlib import Path

from glassflow.modules.cutting.conversion import input_from_snapshot
from glassflow.modules.cutting.domain import Assignment, MaterialSpec, PartSpec, RemnantSpec, Snapshot
from glassflow.modules.cutting.geometry import validate_plan
from glassflow.modules.cutting.solver import CuttingSolver, SolverSettings
from glassflow.modules.cutting.source_io import load_pack

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUDGET = 20.0
MEMORY = 1024**3
SEEDS = (11, 29, 53)
FAMILIES = ("open", "capacity", "conflicts")

# Reuse only documented OS resource observers. No previous experimental solver,
# family builder or selected solution is used by H1.
SPEC = importlib.util.spec_from_file_location("prior_resource_observers", HERE.parent / "post_cutting" / "compare.py")
RESOURCES = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RESOURCES)


def fractional_profit_upper(items, capacity):
    total = 0.0
    for weight, profit in sorted(items, key=lambda x: x[1] / x[0], reverse=True):
        if profit <= 0 or capacity <= 0:
            continue
        take = min(float(weight), float(capacity))
        total += take * profit / weight
        capacity -= take
    return total


class ObservedBaseline(CuttingSolver):
    """Search logic is unchanged; count native pricing calls in both variants."""

    inside_pricing = False

    def price_cpsat(self, *args, **kwargs):
        self.inside_pricing = True
        try:
            return super().price_cpsat(*args, **kwargs)
        finally:
            self.inside_pricing = False

    def cpsat_pack(self, *args, **kwargs):
        if self.inside_pricing:
            self.stats["observed_exact_pricing_calls"] += 1
            self.cb.progress("observed_exact_pricing", self.stats["observed_exact_pricing_calls"], None)
        return super().cpsat_pack(*args, **kwargs)


class PriorityPricing(ObservedBaseline):
    def price_cpsat(self, duals, budget_remnants, seconds):
        pi, mu, lam = duals
        originals = set(self.p.original_available)
        remnants = [r for r in self.p.available if r in self.p.by_remnant and not self.s.is_tempered(self.s.remnants[r].material_id)]
        self.rng.shuffle(remnants)  # Preserve seeded tie diversification.
        potentials = {}
        for rid in remnants:
            remnant = self.s.remnants[rid]
            items = [((self.s.parts[pid].length_mm + 3) * (self.s.parts[pid].width_mm + 3),
                      max(0.0, self.s.parts[pid].area - pi.get(pid, 0.0))) for pid in self.p.by_remnant[rid]]
            potentials[rid] = fractional_profit_upper(items, (remnant.length_mm - 7) * (remnant.width_mm - 7)) - mu.get(rid, 0.0) - (lam if rid in originals else 0.0)
        ordered = sorted(remnants, key=lambda rid: -potentials[rid])
        positive = [rid for rid in ordered if potentials[rid] > 1e-3]
        self.stats["h1_priority_rounds"] += 1
        self.stats["h1_positive_potential_remnants"] += len(positive)
        added = 0
        self.inside_pricing = True
        try:
            for rid in positive[:budget_remnants]:
                if self.should_stop(reserve=5):
                    break
                values = {pid: self.s.parts[pid].area - pi.get(pid, 0.0) for pid in self.p.by_remnant[rid]}
                candidates = [pid for pid, value in values.items() if value > 1e-6 or pid in self.p.required.get(rid, ())]
                if not candidates:
                    continue
                ints = {pid: max(0, int(round(values[pid]))) for pid in candidates}
                for pattern in self.cpsat_pack([rid], candidates, ints, seconds):
                    reduced = sum(values[pid] for pid in pattern.part_ids) - mu.get(rid, 0.0) - (lam if rid in originals else 0.0)
                    if self.p.pattern_ok_for_locks(pattern) and reduced > 1e-3 and self.pool.add(pattern):
                        added += 1
        finally:
            self.inside_pricing = False
        self.stats["h1_pricing_columns_added"] += added
        return added


def build(family, seed):
    if family == "open":
        return load_pack(ROOT / "inputs/PACK_for_teams/1_ostatki")
    rng = random.Random(2026112801 + (family == "conflicts"))
    materials = {"clear": MaterialSpec("clear", False, Decimal("4500")),
                 "mirror": MaterialSpec("mirror", False, Decimal("9500"))}
    stock, parts = {}, {}
    for i in range(24):
        rid = f"H1-{family}-{seed}-piece-{i * 19 + 7}"
        material = "mirror" if family == "conflicts" and i % 2 else "clear"
        if family == "capacity":
            length, width = (rng.randrange(900, 1251, 25), rng.randrange(600, 851, 25)) if i < 8 else (
                rng.randrange(340, 621, 20), rng.randrange(230, 451, 20))
        else:
            length, width = rng.randrange(650, 951, 25), rng.randrange(350, 651, 25)
        stock[rid] = RemnantSpec(rid, material, length, width, family == "conflicts" and i % 11 == 0,
                                i + 3, "available", 0, f"Synthetic rack {i % 4}", True)
    for i in range(60):
        pid = f"H1-{family}-{seed}-part-{i * 23 + 13}"
        material = "mirror" if family == "conflicts" and i % 2 else "clear"
        if family == "capacity":
            length, width = rng.randrange(180, 1101, 20), rng.randrange(120, 601, 20)
        elif i % 3 == 0:
            length, width = rng.randrange(700, 1051, 25), rng.randrange(110, 181, 10)
        elif i % 3 == 1:
            length, width = rng.randrange(300, 501, 20), rng.randrange(300, 501, 20)
        else:
            length, width = rng.randrange(100, 301, 20), rng.randrange(100, 301, 20)
        parts[pid] = PartSpec(pid, f"H1-{family}-{seed}-order-{i // 2}", material, length, width, i % 7 == 0)
    return Snapshot(f"H1-{family}-{seed}", materials, stock, parts)


def digest(snapshot):
    body = input_from_snapshot(snapshot).model_dump(mode="json", exclude={"config"})
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def freeze():
    directory = HERE / "inputs"
    directory.mkdir(exist_ok=True)
    for family, seed in itertools.product(FAMILIES, SEEDS):
        snapshot = build(family, seed)
        value = {"input_sha256": digest(snapshot), "snapshot": input_from_snapshot(snapshot).model_dump(mode="json")}
        path = directory / f"{family}-{seed}.json"
        if path.exists() and json.loads(path.read_text(encoding="utf-8")) != value:
            raise RuntimeError("Frozen inputs already exist with different content")
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Frozen nine paired inputs; no solver trial ran.")


def worker(variant, family, seed):
    affinity = RESOURCES.single_cpu()
    snapshot = build(family, seed)
    frozen = json.loads((HERE / "inputs" / f"{family}-{seed}.json").read_text(encoding="utf-8"))
    if digest(snapshot) != frozen["input_sha256"]:
        raise RuntimeError("Frozen input changed")
    started = time.perf_counter()

    def emit(event, **body):
        print(json.dumps({"event": event, "elapsed": time.perf_counter() - started, **body}), flush=True)

    class Callback:
        def cancelled(self):
            return False

        def progress(self, stage, *_):
            emit("phase", stage=stage, stats=dict(solver.stats))

        def incumbent(self, value):
            rows = value.rows(snapshot)
            if not validate_plan(snapshot, rows).valid:
                raise RuntimeError("Invalid incumbent")
            emit("incumbent", area=value.covered_area, full_orders=value.full_orders,
                free_original=value.free_original, stats=value.stats,
                rows=[dict(part_id=a.part_id, remnant_id=a.remnant_id, x_mm=a.x_mm, y_mm=a.y_mm,
                           rot=a.rot, lock_kind=a.lock_kind) for a in rows])

    solver_class = ObservedBaseline if variant == "baseline" else PriorityPricing
    solver = solver_class(snapshot, SolverSettings(profile="standard", seed=seed, time_limit_seconds=BUDGET,
        workers=1, minimum_free_remnants=5, max_pool_patterns=10000), callbacks=Callback())
    emit("started", input_sha256=digest(snapshot), cpu_affinity=affinity)
    outcome = solver.run()
    emit("finished", stats=outcome.stats, stop_reason=outcome.stop_reason, search_status=outcome.search_status,
         peak_rss_bytes=RESOURCES.peak_rss(os.getpid()))


def trial(variant, family, seed, directory):
    process = subprocess.Popen([sys.executable, str(__file__), "--worker", variant, "--family", family, "--seed", str(seed)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
        creationflags=0x08000000 if os.name == "nt" else 0,
        env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
    events = queue.Queue()

    def reader():
        for line in process.stdout:
            try:
                events.put(json.loads(line))
            except ValueError:
                events.put({"event": "parse_error"})

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    launched = time.monotonic()
    deadline = launched + 30
    peak, first, selected, detail, affinity, startup = 0, None, None, None, None, None
    stop = "process_finished"
    log = []
    while process.poll() is None or thread.is_alive() or not events.empty():
        peak = max(peak, RESOURCES.peak_rss(process.pid))
        try:
            event = events.get(timeout=.02)
        except queue.Empty:
            event = None
        if event:
            log.append({k: v for k, v in event.items() if k != "rows"})
            if event["event"] == "started":
                startup = time.monotonic() - launched
                deadline = time.monotonic() + BUDGET + .15
                affinity = event["cpu_affinity"]
            elif event["event"] == "incumbent" and event["elapsed"] <= BUDGET:
                first = event["elapsed"] if first is None else first
                selected = event
            elif event["event"] == "finished":
                detail = event
                peak = max(peak, event["peak_rss_bytes"])
        if process.poll() is None and (peak > MEMORY or time.monotonic() > deadline):
            stop = "memory_limit" if peak > MEMORY else "common_deadline"
            process.kill()
            break
    process.wait(timeout=5)
    thread.join(timeout=2)
    snapshot = build(family, seed)
    valid = bool(selected and validate_plan(snapshot, [Assignment(**r) for r in selected["rows"]]).valid
                 and selected["free_original"] >= 5)
    value = {"variant": variant, "family": family, "seed": seed, "input_sha256": digest(snapshot),
        "budget_seconds": BUDGET, "workers": 1, "cpu_affinity": affinity, "startup_seconds": startup,
        "memory_limit_bytes": MEMORY, "peak_rss_bytes": peak, "valid_complete": valid,
        "first_valid_seconds": first, "selected": selected, "process_stop": stop, "finished": detail,
        "exit_code": process.returncode, "stderr_tail": process.stderr.read()[-1000:], "events": log}
    (directory / f"{family}-{seed}-{variant}.json").write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return value


def compare():
    stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime())
    directory = HERE / "results" / f"H1-v1-{stamp}"
    directory.mkdir(parents=True, exist_ok=False)
    report = {"hypothesis": "H1 capacity-prioritised exact pricing", "platform": platform.platform(),
        "code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "candidate_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "protocol_sha256": hashlib.sha256((HERE / "PROTOCOL.md").read_bytes()).hexdigest(),
        "resource_observer_sha256": hashlib.sha256((HERE.parent / "post_cutting/compare.py").read_bytes()).hexdigest(),
        "trials": [], "decision": "incomplete"}
    for index, (family, seed) in enumerate(itertools.product(FAMILIES, SEEDS)):
        variants = ("baseline", "H1") if index % 2 == 0 else ("H1", "baseline")
        for variant in variants:
            value = trial(variant, family, seed, directory)
            report["trials"].append(value)
            (directory / "comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"family": family, "seed": seed, "variant": variant,
                "area": value["selected"]["area"] if value["selected"] else None, "valid": value["valid_complete"]}), flush=True)
    pairs = []
    for family, seed in itertools.product(FAMILIES, SEEDS):
        baseline, candidate = (next(t for t in report["trials"] if t["family"] == family and t["seed"] == seed
                                    and t["variant"] == variant) for variant in ("baseline", "H1"))
        delta = candidate["selected"]["area"] - baseline["selected"]["area"] if baseline["selected"] and candidate["selected"] else None
        total = sum(p.area for p in build(family, seed).parts.values())
        exercised = bool(candidate["selected"] and any(e.get("stats", {}).get("h1_priority_rounds", 0) > 0
            and e.get("stats", {}).get("observed_exact_pricing_calls", 0) > 0
            and e.get("elapsed", BUDGET + 1) <= candidate["selected"]["elapsed"] for e in candidate["events"]))
        pairs.append({"family": family, "seed": seed, "delta_area_mm2": delta, "total_area_mm2": total,
                      "h1_exercised_before_selected": exercised})
    deltas = [p["delta_area_mm2"] for p in pairs if p["delta_area_mm2"] is not None]
    guards = all(t["valid_complete"] and t["peak_rss_bytes"] <= MEMORY and t["cpu_affinity"]
                 and len(t["cpu_affinity"]) == 1 for t in report["trials"])
    guards = guards and len({tuple(t["cpu_affinity"] or []) for t in report["trials"]}) == 1
    wins = [p for p in pairs if p["delta_area_mm2"] is not None and p["delta_area_mm2"] > 0
            and p["h1_exercised_before_selected"]]
    promotion = guards and len(deltas) == 9 and statistics.median(deltas) > 0 and len(wins) >= 4 and len({p["family"] for p in wins}) >= 2 and all(p["delta_area_mm2"] >= -.001 * p["total_area_mm2"] for p in pairs)
    report.update(pairs=pairs, median_delta_area_mm2=statistics.median(deltas) if deltas else None,
                  guards_passed=guards, decision="eligible_for_independent_promotion_review" if promotion else "NO_PROMOTION")
    (directory / "comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"report": str(directory / "comparison.json"), "decision": report["decision"]}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--worker", choices=["baseline", "H1"])
    parser.add_argument("--family", choices=FAMILIES)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    if args.freeze:
        freeze()
    elif args.worker:
        worker(args.worker, args.family, args.seed)
    elif args.run:
        compare()
    else:
        parser.error("Choose --freeze or --run")
