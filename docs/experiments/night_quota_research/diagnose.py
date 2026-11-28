"""Serial warm development probe. Run from the repository root with backend in PYTHONPATH."""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "night_cutting_v3"))
from worker import CORE, VALIDATOR, geometry_digest, instance, official_check  # noqa: E402

# isort: split
from projection import capture, first_greedy, project, refit  # noqa: E402

from glassflow.modules.cutting.engine import CuttingEngine  # noqa: E402
from glassflow.modules.cutting.scenarios import canonical_candidate  # noqa: E402


def run():
    data = instance("quota", 1709, 17, 8811)
    data.config.profile = "quick"
    data.config.time_limit_seconds = 1
    start = time.perf_counter()
    baseline = canonical_candidate(data, CuttingEngine().solve(data))
    baseline_seconds = time.perf_counter() - start
    assert baseline is not None
    baseline = capture(data, baseline)
    start = time.perf_counter()
    raw = baseline.model_copy(update={"placements": first_greedy(data)})
    relaxed = data.model_copy(update={"config": data.config.model_copy(update={"minimum_free_remnants": 0})})
    raw_checked = canonical_candidate(relaxed, raw)
    assert raw_checked is not None and canonical_candidate(data, raw) is None
    result = project(data, raw, baseline)
    assert result.projected is not None
    best, refitted = refit(data, result)
    search_seconds = time.perf_counter() - start
    assert search_seconds <= 1, "Warm diagnostic exceeded the registered search budget"

    def witness(plan, task):
        checked = canonical_candidate(task, plan)
        assert checked is not None
        return {"area_mm2": checked.metrics.covered_area_mm2, "orders": checked.metrics.fully_covered_orders,
                "free_originals": checked.free_original_remnant_ids, "missing": checked.metrics.missing,
                "invalid": checked.metrics.invalid, "official_geometry_errors": official_check(task, checked),
                "rows": [p.model_dump() for p in checked.placements]}

    return {"geometry_sha256": geometry_digest(data), "family": "quota", "geometry_seed": 1709,
            "solver_seed": 17, "permutation_seed": 8811, "minimum_free": data.config.minimum_free_remnants,
            "original_count": sum(r.original for r in data.remnants), "parts": len(data.parts),
            "core": CORE, "baseline_warm_seconds": baseline_seconds, "projection_and_refit_warm_seconds": search_seconds,
            "validator_sha256": hashlib.sha256(VALIDATOR.read_bytes()).hexdigest(),
            "baseline": witness(baseline, data), "raw_only_quota_relaxed": witness(raw_checked, relaxed),
            "released": result.released, "projection": witness(result.projected, data),
            "refit": witness(refitted, data) if refitted else None, "selected": witness(best, data)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for stage in ("baseline", "raw_only_quota_relaxed", "projection", "refit", "selected"):
        record = result[stage]
        print(stage, (record["area_mm2"], len(record["free_originals"])) if record else None)
