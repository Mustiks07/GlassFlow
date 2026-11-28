"""Build a new registry from preserved v2 and explicit reviewed replacement facts.

No network access and no inference of customer demand. Run from any directory:
    uv run python data/buyers/build_independent_v3.py
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIELDS = ["name", "city", "category", "url", "why", "source_url", "score"]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    source = ROOT / "buyers.independent-v2.csv"
    evidence_source = ROOT / "evidence.independent-v2.json"
    research_path = ROOT / "next_stage_research_v3.json"
    rows = list(csv.DictReader(io.StringIO(source.read_text(encoding="utf-8"))))
    previous = json.loads(evidence_source.read_text(encoding="utf-8"))
    research = json.loads(research_path.read_text(encoding="utf-8"))
    replacements = {row["replaces_name"]: row for row in research["replacements"]}
    assert len(replacements) == 4
    assert set(replacements) <= {row["name"] for row in rows}
    retained = {row["name"] for row in rows} - set(replacements)
    records = [row for row in previous["records"] if row["name"] in retained]
    transformed = []
    for row in rows:
        candidate = replacements.get(row["name"])
        if candidate is None:
            transformed.append(row)
            continue
        transformed.append({field: candidate[field] for field in FIELDS})
        profile = candidate["supported_profile"]
        applications = []
        for application in candidate["applications"]:
            material_ids = ["mirror-4"] if application == "mirror_interior" else ["clear-4", "clear-6", "clear-8"]
            applications.append({
                "application": application,
                "material_ids": material_ids,
                "min_dimensions": {"length_mm": 100, "width_mm": 100},
                "max_dimensions": {"length_mm": 2000, "width_mm": 1500},
                "requires_cutting": True,
                "dimensions_basis": "Инженерное допущение отбора: 100×100–2000×1500 мм. Это не заявленный диапазон закупки; материал, толщина, размеры и безопасность требуют согласования с организацией.",
                "activity": profile,
                "source_url": candidate["source_url"],
                "checked_at": research["reviewed_at"],
            })
        records.append({
            "name": candidate["name"], "city": candidate["city"],
            "profile": profile, "source_url": candidate["source_url"],
            "checked_at": research["reviewed_at"], "reviewer": research["reviewer"],
            "confirmation": profile, "entity_id": candidate["entity_id"],
            "applications": applications,
            "verification_scope": "public_identity_city_activity_not_procurement",
            "uncertainties": candidate["uncertainties"], "confirmed_buyer_demand": False,
        })
    assert len(transformed) == len(records) == 50
    assert len({row["name"].casefold().strip() for row in transformed}) == 50
    assert len({row["entity_id"] for row in records}) == 50
    assert sum(row["city"] == "Астана" for row in transformed) >= 30
    assert len({row["category"] for row in transformed}) >= 5
    output = ROOT / "buyers.independent-v3.csv"
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(transformed)
    payload = {
        "dedupe_policy": previous["dedupe_policy"],
        "transform_version": "independent-semantic-v3-2026-11-28",
        "source_csv_sha256": digest(source),
        "source_evidence_sha256": digest(evidence_source),
        "research_sha256": digest(research_path),
        "validated_csv_sha256": digest(output),
        "application_policy": research["application_policy"],
        "reviewer_scope": research["method"],
        "replaced_names": sorted(replacements),
        "records": sorted(records, key=lambda record: record["entity_id"]),
    }
    (ROOT / "evidence.independent-v3.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"count": len(transformed), "astana": sum(row["city"] == "Астана" for row in transformed),
                      "categories": len({row["category"] for row in transformed}), "replacements": len(replacements),
                      "csv_sha256": digest(output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
