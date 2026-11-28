"""Replay the frozen H03 master on the identical quota snapshot and two known pattern pools."""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "night_cutting_v3"))
from worker import CORE, Study, geometry_digest, instance, official_check  # noqa: E402

# isort: split
from projection import admissible_groups, capture, first_greedy  # noqa: E402

from glassflow.modules.cutting.engine import CuttingEngine  # noqa: E402
from glassflow.modules.cutting.scenarios import canonical_candidate  # noqa: E402


def run():
    data = instance("quota", 1709, 17, 8811)
    data.config.profile = "quick"
    data.config.time_limit_seconds = 1
    baseline = canonical_candidate(data, CuttingEngine().solve(data))
    assert baseline is not None and baseline.metrics.covered_area_mm2 == 0
    assert official_check(data, baseline) == 0
    baseline = capture(data, baseline)
    raw = baseline.model_copy(update={"placements": first_greedy(data)})
    donor = Study(data, baseline)
    validations = {}
    for rid, single in admissible_groups(data, raw, baseline, official_check):
        validations[rid] = {"area_mm2": single.metrics.covered_area_mm2,
                            "free": single.metrics.free_original_remnants,
                            "official_errors": official_check(data, single)}
        donor.observe(single, "collect")
    record = {"geometry_sha256": geometry_digest(data), "seed": data.config.seed, "core": CORE,
              "budget_seconds_per_master": 0.3, "admitted_groups": validations, "arms": {}}
    for arm in ("empty", "seeded"):
        study = Study(data, baseline)
        if arm == "seeded":
            for rid, patterns in donor.pool.items():
                study.pool[rid].update(patterns)
        assert study.best.metrics.covered_area_mm2 == 0
        start = time.perf_counter()
        study.exchange(time.monotonic() + 0.3)
        elapsed = time.perf_counter() - start
        valid = canonical_candidate(data, study.best)
        assert valid is not None
        record["arms"][arm] = {"area_mm2": valid.metrics.covered_area_mm2,
            "free": valid.free_original_remnant_ids, "orders": valid.metrics.fully_covered_orders,
            "patterns": sum(len(group) for group in study.pool.values()), "status_counts": dict(study.stats),
            "missing": valid.metrics.missing, "invalid": valid.metrics.invalid,
            "official_errors": official_check(data, valid), "elapsed_seconds": elapsed,
            "rows": [p.model_dump() for p in valid.placements]}
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run()
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    for arm, r in result["arms"].items():
        print(arm, r["patterns"], r["area_mm2"], r["status_counts"])
