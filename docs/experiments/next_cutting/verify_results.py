"""Post-run check of retained H1 evidence; never executes or imports the solver.

Reads frozen transport inputs rather than the trial generator or candidate subclass.
Only retained selected placements can be replayed: earlier event logs omit rows.
"""

import argparse
import hashlib
import itertools
import json
import statistics
import subprocess
from collections import defaultdict
from pathlib import Path

from glassflow.contracts.cutting import SolveInput
from glassflow.modules.cutting.conversion import snapshot_from_input
from glassflow.modules.cutting.domain import Assignment
from glassflow.modules.cutting.geometry import validate_plan

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FROZEN_COMMIT = "56ad6aa343dcaac743dbf0549393a1f201c63d36"


def sha(body):
    return hashlib.sha256(body).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False).encode()


def verify(directory):
    report_path = directory / "comparison.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    errors, warnings, observations = [], [], []
    frozen_paths = ["PROTOCOL.md", "compare.py"] + [
        f"inputs/{family}-{seed}.json"
        for family, seed in itertools.product(("open", "capacity", "conflicts"), (11, 29, 53))
    ]
    sources = []
    for name in frozen_paths:
        path = HERE / name
        old = subprocess.check_output(["git", "show", f"{FROZEN_COMMIT}:{path.relative_to(ROOT).as_posix()}"], cwd=ROOT)
        # Git stores LF; working trees on Windows may use CRLF.
        same = path.read_bytes().replace(b"\r\n", b"\n") == old.replace(b"\r\n", b"\n")
        sources.append({"path": name, "sha256": sha(path.read_bytes()), "same_as_frozen_commit": same})
        if not same:
            errors.append(f"Frozen source changed: {name}")
    recorded_sources = {
        "candidate_source_sha256": HERE / "compare.py",
        "protocol_sha256": HERE / "PROTOCOL.md",
        "resource_observer_sha256": HERE.parent / "post_cutting/compare.py",
    }
    for key, path in recorded_sources.items():
        if sha(path.read_bytes()) != report[key]:
            errors.append(f"Report source hash mismatch: {key}")
    expected_order = []
    for index, (family, seed) in enumerate(itertools.product(("open", "capacity", "conflicts"), (11, 29, 53))):
        variants = ("baseline", "H1") if index % 2 == 0 else ("H1", "baseline")
        expected_order.extend((family, seed, variant) for variant in variants)
    actual_order = [(t["family"], t["seed"], t["variant"]) for t in report["trials"]]
    if actual_order != expected_order:
        errors.append("Missing, duplicated or out-of-order observations")
    for trial in report["trials"]:
        name = f"{trial['family']}-{trial['seed']}-{trial['variant']}"
        path = directory / f"{name}.json"
        if json.loads(path.read_text(encoding="utf-8")) != trial:
            errors.append(f"Trial/report mismatch: {name}")
        frozen = json.loads((HERE / "inputs" / f"{trial['family']}-{trial['seed']}.json").read_text(encoding="utf-8"))
        transport = SolveInput.model_validate(frozen["snapshot"])
        snapshot = snapshot_from_input(transport)
        input_hash = sha(canonical(transport.model_dump(mode="json", exclude={"config"})))
        if input_hash != frozen["input_sha256"] or input_hash != trial["input_sha256"]:
            errors.append(f"Input hash mismatch: {name}")
        selected = trial["selected"]
        if selected is None:
            errors.append(f"No retained incumbent: {name}")
            continue
        rows = [Assignment(**row) for row in selected["rows"]]
        validation = validate_plan(snapshot, rows)
        covered = validation.ok_part_ids
        area = sum(snapshot.parts[pid].area for pid in covered)
        orders = defaultdict(list)
        for part in snapshot.parts.values():
            orders[part.order_id].append(part.part_id)
        full = sum(all(pid in covered for pid in parts) for parts in orders.values())
        used = set(covered.values())
        free = sum(r.original and r.status == "available" and rid not in used for rid, r in snapshot.remnants.items())
        valid = validation.valid and area == selected["area"] and full == selected["full_orders"] and free == selected["free_original"] and free >= 5
        budget = trial["budget_seconds"] == 20 and trial["workers"] == 1 and selected["elapsed"] <= 20
        resource = 0 < trial["peak_rss_bytes"] <= 1024**3 and trial["memory_limit_bytes"] == 1024**3 and len(trial["cpu_affinity"] or []) == 1
        if not (valid and budget and resource and trial["valid_complete"]):
            errors.append(f"Validation/metric/budget/resource mismatch: {name}")
        if trial["stderr_tail"]:
            warnings.append(f"Nonempty stderr retained: {name}")
        if trial["peak_rss_bytes"] < 32 * 1024**2:
            warnings.append(f"Implausibly low sampled peak for imported native solver: {name}; memory ceiling is observational, not an OS hard limit")
        observations.append({"observation": name, "trial_file_sha256": sha(path.read_bytes()),
            "input_sha256": input_hash, "selected_rows_sha256": sha(canonical(selected["rows"])),
            "selected_elapsed": selected["elapsed"], "area_mm2": area, "covered_parts": len(covered),
            "full_orders": full, "free_original": free, "independently_valid": valid,
            "budget_evidence_valid": budget, "observed_resource_values_within_limits": resource,
            "stop": trial["process_stop"], "exit_code": trial["exit_code"]})
    if len({tuple(t["cpu_affinity"] or []) for t in report["trials"]}) != 1:
        errors.append("CPU affinity differed")
    pairs = []
    for family, seed in itertools.product(("open", "capacity", "conflicts"), (11, 29, 53)):
        baseline, candidate = [next(t for t in report["trials"] if (t["family"], t["seed"], t["variant"]) == (family, seed, v)) for v in ("baseline", "H1")]
        frozen = json.loads((HERE / "inputs" / f"{family}-{seed}.json").read_text(encoding="utf-8"))
        snapshot = snapshot_from_input(SolveInput.model_validate(frozen["snapshot"]))
        delta = candidate["selected"]["area"] - baseline["selected"]["area"]
        exercised = any(e.get("stats", {}).get("h1_priority_rounds", 0) > 0 and e.get("stats", {}).get("observed_exact_pricing_calls", 0) > 0 and e["elapsed"] <= candidate["selected"]["elapsed"] for e in candidate["events"])
        pairs.append({"family": family, "seed": seed, "delta_area_mm2": delta,
            "total_area_mm2": snapshot.total_part_area, "h1_exercised_before_selected": exercised})
    if pairs != report["pairs"]:
        errors.append("Pair deltas/attribution mismatch")
    wins = [p for p in pairs if p["delta_area_mm2"] > 0 and p["h1_exercised_before_selected"]]
    median = statistics.median(p["delta_area_mm2"] for p in pairs)
    gates = {"all_18_retained_results_valid": len(observations) == 18 and all(o["independently_valid"] for o in observations),
        "all_observed_resources_and_budgets_valid": all(o["budget_evidence_valid"] and o["observed_resource_values_within_limits"] for o in observations),
        "positive_median": median > 0, "four_attributable_wins": len(wins) >= 4,
        "wins_in_two_families": len({p["family"] for p in wins}) >= 2,
        "no_regression_beyond_0_1_percent_demand": all(p["delta_area_mm2"] >= -.001 * p["total_area_mm2"] for p in pairs)}
    decision = "eligible_for_independent_promotion_review" if all(gates.values()) and not errors else "NO_PROMOTION"
    if decision != report["decision"] or median != report["median_delta_area_mm2"]:
        errors.append("Frozen decision differs from recalculation")
    value = {"verification": "post_run_no_solver_selected_rows_and_frozen_sources", "source_commit": report["code_commit"],
        "frozen_commit": FROZEN_COMMIT, "report_sha256": sha(report_path.read_bytes()), "sources": sources,
        "observations": observations, "pairs": pairs, "gates": gates, "median_delta_area_mm2": median,
        "decision": decision, "errors": errors, "warnings": warnings,
        "limits": ["Only selected placements retained; earlier event rows cannot be independently replayed from the event log.",
            "Windows native peak working set sampling is observed evidence, not an OS-enforced memory ceiling; one low sample is flagged.",
            "This is a post-run checker by the C2 author using the production independent geometry validator, not an external blind review."]}
    target = directory / "verification.json"
    target.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"verification": str(target), "errors": errors, "warnings": warnings, "gates": gates, "decision": decision}))
    return bool(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    raise SystemExit(verify(parser.parse_args().directory))
