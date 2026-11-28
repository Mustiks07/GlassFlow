"""Independent H1 evidence audit. Never imports the experiment driver or runs a solver.

Only frozen JSON, Git bytes and the strict geometry validator are read. Output is
separate from the author's immutable verification.json and measured observations.
"""

import hashlib
import itertools
import json
import statistics
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from glassflow.contracts.cutting import SolveInput
from glassflow.modules.cutting.conversion import snapshot_from_input
from glassflow.modules.cutting.domain import Assignment
from glassflow.modules.cutting.geometry import validate_plan

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "docs/experiments/next_cutting"
RESULTS = HERE / "results/H1-v1-20261128T181430"
FROZEN = "56ad6aa343dcaac743dbf0549393a1f201c63d36"
PUBLISHED = "fbd2d278fe90ca4b8032e8c2eaba75515155d172"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")


def git_bytes(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT)


def main():
    raw_report = (RESULTS / "comparison.json").read_bytes()
    report = json.loads(raw_report)
    author_bytes = (RESULTS / "verification.json").read_bytes()
    author = json.loads(author_bytes)
    errors, warnings, source_checks, observations, pairs = [], [], [], [], []
    frozen_files = ["docs/experiments/next_cutting/PROTOCOL.md", "docs/experiments/next_cutting/compare.py",
                    "docs/experiments/post_cutting/compare.py", "backend/glassflow/modules/cutting/solver.py"]
    frozen_files += [f"docs/experiments/next_cutting/inputs/{family}-{seed}.json"
                    for family, seed in itertools.product(("open", "capacity", "conflicts"), (11, 29, 53))]
    for path in frozen_files:
        before, run, current = git_bytes(FROZEN, path), git_bytes(report["code_commit"], path), (ROOT / path).read_bytes()
        source_checks.append(dict(path=path, frozen_sha256=sha(before), run_commit_sha256=sha(run),
            current_sha256=sha(current), frozen_equals_run=before == run,
            current_equals_frozen=current == before, lf_equivalent=current.replace(b"\r\n", b"\n") == before.replace(b"\r\n", b"\n")))
        if before != run or not source_checks[-1]["lf_equivalent"]:
            errors.append(f"Frozen source changed: {path}")
    for key, path in [("candidate_source_sha256", HERE / "compare.py"), ("protocol_sha256", HERE / "PROTOCOL.md"),
                      ("resource_observer_sha256", HERE.parent / "post_cutting/compare.py")]:
        if report[key] != sha(path.read_bytes()):
            errors.append(f"Recorded source SHA mismatch: {key}")
    expected_order = []
    for index, (family, seed) in enumerate(itertools.product(("open", "capacity", "conflicts"), (11, 29, 53))):
        expected_order.extend((family, seed, variant) for variant in (("baseline", "H1") if index % 2 == 0 else ("H1", "baseline")))
    if expected_order != [(t["family"], t["seed"], t["variant"]) for t in report["trials"]]:
        errors.append("Published observations missing, duplicated or out of order")
    if author["report_sha256"] != sha(raw_report):
        errors.append("Author verification report byte SHA does not match comparison")
    published = [RESULTS / "comparison.json", RESULTS / "verification.json"]
    author_observations = {r["observation"]: r for r in author["observations"]}
    for trial in report["trials"]:
        name = f"{trial['family']}-{trial['seed']}-{trial['variant']}"
        path = RESULTS / (name + ".json")
        published.append(path)
        raw = path.read_bytes()
        if json.loads(raw) != trial:
            errors.append(f"Individual trial/report body differs: {name}")
        if sha(raw) != author_observations[name]["trial_file_sha256"]:
            errors.append(f"Individual trial byte hash differs: {name}")
        transport = json.loads((HERE / "inputs" / f"{trial['family']}-{trial['seed']}.json").read_bytes())
        data = SolveInput.model_validate(transport["snapshot"])
        digest = sha(canonical(data.model_dump(mode="json", exclude={"config"})))
        if digest != transport["input_sha256"] or digest != trial["input_sha256"]:
            errors.append(f"Input hash differs: {name}")
        snapshot = snapshot_from_input(data)
        selected = trial["selected"]
        checked = validate_plan(snapshot, [Assignment(**row) for row in selected["rows"]])
        covered = set(checked.ok_part_ids)
        area = sum(snapshot.parts[pid].area for pid in covered)
        orders = defaultdict(set)
        for part in snapshot.parts.values():
            orders[part.order_id].add(part.part_id)
        full = sum(pids <= covered for pids in orders.values())
        used = set(checked.ok_part_ids.values())
        free = sum(remnant.original and remnant.status == "available" and rid not in used for rid, remnant in snapshot.remnants.items())
        if not checked.valid or (area, full, free) != (selected["area"], selected["full_orders"], selected["free_original"]) or free < 5:
            errors.append(f"Selected plan validation/count mismatch: {name}")
        if not trial["valid_complete"]:
            errors.append(f"Driver did not declare this retained observation complete/valid: {name}")
        retained_events = [e for e in trial["events"] if e.get("event") == "incumbent" and e["elapsed"] <= 20]
        selected_without_rows = {k: v for k, v in selected.items() if k != "rows"}
        if not retained_events or selected_without_rows != retained_events[-1]:
            errors.append(f"Selected result is not last retained in-budget incumbent: {name}")
        if not (trial["budget_seconds"] == 20 and trial["workers"] == 1 and selected["elapsed"] <= 20
                and len(trial["cpu_affinity"] or []) == 1 and 0 < trial["peak_rss_bytes"] <= trial["memory_limit_bytes"] == 1024**3):
            errors.append(f"Observed budget/resource fields disagree: {name}")
        if trial["peak_rss_bytes"] < 32 * 1024**2:
            warnings.append(f"Implausibly low observed memory peak: {name}: {trial['peak_rss_bytes']} bytes; hard enforcement unproven")
        row_hash = sha(canonical(selected["rows"]))
        if row_hash != author_observations[name]["selected_rows_sha256"]:
            errors.append(f"Selected placement SHA differs: {name}")
        observations.append(dict(name=name, valid=checked.valid, area_mm2=area, full_orders=full, free_original=free,
            raw_file_sha256=sha(raw), selected_rows_sha256=row_hash, selected_elapsed=selected["elapsed"],
            stop=trial["process_stop"], exit_code=trial["exit_code"], peak_rss_bytes=trial["peak_rss_bytes"]))
    byte_checks = []
    for path in published:
        relative = path.relative_to(ROOT).as_posix()
        same = path.read_bytes() == git_bytes(PUBLISHED, relative)
        byte_checks.append(dict(path=relative, byte_equal_to_published_commit=same, sha256=sha(path.read_bytes())))
        if not same:
            errors.append(f"Raw published bytes changed across checkout: {relative}")
    for family, seed in itertools.product(("open", "capacity", "conflicts"), (11, 29, 53)):
        baseline, candidate = [next(t for t in report["trials"] if (t["family"], t["seed"], t["variant"]) == (family, seed, variant)) for variant in ("baseline", "H1")]
        data = json.loads((HERE / "inputs" / f"{family}-{seed}.json").read_bytes())["snapshot"]
        demand = sum(p["dimensions"]["length_mm"] * p["dimensions"]["width_mm"] for p in data["parts"])
        delta = candidate["selected"]["area"] - baseline["selected"]["area"]
        exercised = any(e.get("stats", {}).get("h1_priority_rounds", 0) > 0 and e.get("stats", {}).get("observed_exact_pricing_calls", 0) > 0
                        and e["elapsed"] <= candidate["selected"]["elapsed"] for e in candidate["events"])
        pairs.append(dict(family=family, seed=seed, delta_area_mm2=delta, total_area_mm2=demand,
            h1_exercised_before_selected=exercised, regression_within_frozen_limit=delta * 1000 >= -demand,
            delta_percent_of_demand=100 * delta / demand))
    deltas = [p["delta_area_mm2"] for p in pairs]
    affinities = {tuple(t["cpu_affinity"] or []) for t in report["trials"]}
    if len(affinities) != 1:
        errors.append("Native-process affinity differs between paired observations")
    pair_keys = ("family", "seed", "delta_area_mm2", "total_area_mm2", "h1_exercised_before_selected")
    if [{k: pair[k] for k in pair_keys} for pair in pairs] != report["pairs"]:
        errors.append("Published pair deltas/denominators/attribution disagree")
    if statistics.median(deltas) != report["median_delta_area_mm2"]:
        errors.append("Published median disagrees")
    wins = [p for p in pairs if p["delta_area_mm2"] > 0 and p["h1_exercised_before_selected"]]
    promotion = not errors and len(observations) == 18 and statistics.median(deltas) > 0 and len(wins) >= 4 and len({p["family"] for p in wins}) >= 2 and all(p["regression_within_frozen_limit"] for p in pairs)
    decision = "eligible_for_independent_promotion_review" if promotion else "NO_PROMOTION"
    if decision != report["decision"]:
        errors.append("Frozen decision does not match independent recalculation")
    folders = sorted(p.name for p in (HERE / "results").iterdir() if p.is_dir())
    deleted_results = subprocess.check_output(["git", "log", "--all", "--diff-filter=D", "--format=%H", "--name-only", "--", "docs/experiments/next_cutting/results"], cwd=ROOT, text=True).strip()
    value = dict(schema="independent-h1-selected-evidence-review-v1", measured_source_commit=report["code_commit"],
        frozen_commit=FROZEN, published_results_commit=PUBLISHED, sources=source_checks, published_byte_checks=byte_checks,
        observations=observations, pairs=pairs, median_delta_area_mm2=statistics.median(deltas),
        pair_outcomes={kind: sum(("win" if d > 0 else "loss" if d < 0 else "tie") == kind for d in deltas) for kind in ("win", "tie", "loss")},
        process_stops=dict(Counter(t["process_stop"] for t in report["trials"])), observed_peak_max_bytes=max(t["peak_rss_bytes"] for t in report["trials"]),
        decision=decision, errors=errors, warnings=warnings, hard_memory_enforcement_proven=False,
        visible_result_directories=folders, deleted_result_history=deleted_results,
        limits=["Selected retained rows replayed without running/importing experiment driver or solver; earlier event placement rows were not retained.",
            "Memory values are sampled observations, not OS hard-limit proof; the low sample is disclosed and not repaired by selective rerun.",
            "Visible files and Git history show the published complete series; absence of undocumented external runs cannot be proven from artifacts."])
    output = ROOT / "docs/release/next-stage/independent/H1_INDEPENDENT_RECALCULATION.json"
    output.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    assert (RESULTS / "verification.json").read_bytes() == author_bytes
    print(json.dumps({k: value[k] for k in ("decision", "errors", "warnings", "pair_outcomes", "process_stops", "median_delta_area_mm2", "hard_memory_enforcement_proven")}))
    raise SystemExit(bool(errors))


if __name__ == "__main__":
    main()
