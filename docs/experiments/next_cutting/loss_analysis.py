"""Read-only decomposition of a frozen genuine open solution; no research answers enter runtime."""

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from glassflow.modules.cutting.conversion import input_from_snapshot
from glassflow.modules.cutting.domain import NEW
from glassflow.modules.cutting.eligibility import build_eligibility
from glassflow.modules.cutting.geometry import canonical_tempered, parse_solution_rows, validate_plan
from glassflow.modules.cutting.metrics import compute_metrics
from glassflow.modules.cutting.proofs import create_certificate, verify_certificate
from glassflow.modules.cutting.source_io import load_pack

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent


def main():
    pack = ROOT / "inputs/PACK_for_teams/1_ostatki"
    path = ROOT / "docs/release/audit/final-series-ab5b44a/selected/downloaded/solution.csv"
    snapshot = load_pack(pack)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        assignments, issues = parse_solution_rows(list(csv.DictReader(stream)))
    assert not issues
    assignments = [canonical_tempered(snapshot.parts[a.part_id], snapshot.remnants[a.remnant_id])
        if a.remnant_id != NEW and snapshot.is_tempered(snapshot.parts[a.part_id].material_id) else a
        for a in assignments]
    report = validate_plan(snapshot, assignments)
    assert report.valid
    metrics, _ = compute_metrics(snapshot, report)
    eligibility = build_eligibility(snapshot)
    data = input_from_snapshot(snapshot)
    certificate = create_certificate(data, seconds=2)
    proof = verify_certificate(data, certificate)
    materials = defaultdict(lambda: {"demand_area_mm2": 0, "covered_area_mm2": 0,
        "eligible_uncovered_area_mm2": 0, "ineligible_area_mm2": 0, "uncovered_parts": [], "reasons": {}})
    for pid in snapshot.part_order:
        part = snapshot.parts[pid]
        item = materials[part.material_id]
        item["demand_area_mm2"] += part.area
        if pid in report.ok_part_ids:
            item["covered_area_mm2"] += part.area
        elif eligibility.eligible[pid]:
            item["eligible_uncovered_area_mm2"] += part.area
            item["uncovered_parts"].append({"part_id": pid, "area_mm2": part.area,
                "eligible_remnants": eligibility.eligible[pid]})
        else:
            item["ineligible_area_mm2"] += part.area
            reason = eligibility.reasons[pid]
            item["reasons"][reason] = item["reasons"].get(reason, 0) + 1
    for mid, item in materials.items():
        upper = proof.bound_by_material_numerator_mm2.get(mid, 0)
        item["certified_upper_numerator_mm2"] = upper
        item["denominator"] = certificate.denominator
        item["potential_gap_numerator_mm2"] = max(0, upper - item["covered_area_mm2"] * certificate.denominator)
    result = {"historical_runtime": "ab5b44a", "input_source": str(pack.relative_to(ROOT)),
        "solution_source": str(path.relative_to(ROOT)), "source_sha256": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [pack / "materials.csv", pack / "stock_open.csv", pack / "orders_open.csv", path]},
        "validation": {"invalid": len(report.invalid_part_ids), "missing": len(report.missing_part_ids)},
        "metrics": metrics.model_dump(mode="json"), "materials": dict(materials),
        "certificate_report": proof.model_dump(mode="json"),
        "interpretation": "Upper-bound potential is not a found improvement. Prices are replacement valuation, not profit. "
            "This decomposes a historical accepted open solution; it is not a new closed run or a timed solver comparison."}
    (HERE / "loss-analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "loss-analysis-certificate.json").write_text(certificate.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"covered_area_mm2": metrics.covered_area_mm2, "coverage_percent": metrics.coverage_percent,
        "upper_bound_coverage": certificate.upper_bound_numerator_mm2 / certificate.denominator / metrics.total_area_mm2,
        "materials": {mid: {k: item[k] for k in ("eligible_uncovered_area_mm2", "ineligible_area_mm2", "potential_gap_numerator_mm2")}
                      for mid, item in materials.items()}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
