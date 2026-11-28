"""Publishing the same CSV with different financial meaning must fail review."""

import csv
import hashlib
import io
import json
from pathlib import Path

import pytest

from glassflow.modules.platform.public_facts import check_summary, from_files, verify_identity


def csv_bytes(fields, rows):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(fields)
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def tiny_run():
    sources = dict(materials=csv_bytes(
        ["material_id", "название", "толщина_мм", "цена_нового_стекла_тг_за_м2", "закалённое"],
        [["changed-M", "Тестовое", "4", "1000", "0"]]),
        stock=csv_bytes(["remnant_id", "material_id", "длина_мм", "ширина_мм", "возраст_дней", "дефект", "место"],
            [["changed-R", "changed-M", "100", "100", "", "0", "Test"]]),
        orders=csv_bytes(["order_id", "part_id", "material_id", "длина_мм", "ширина_мм", "премиум", "тип_изделия"],
            [["changed-O", "changed-P1", "changed-M", "20", "30", "0", "Test"],
             ["changed-O", "changed-P2", "changed-M", "20", "30", "0", "Test"]]))
    solution = csv_bytes(["part_id", "remnant_id", "x_mm", "y_mm", "rot"],
        [["changed-P1", "changed-R", 5, 5, 0], ["changed-P2", "NEW", "", "", ""]])
    manifest = dict(status="ready", run_id="synthetic-publishing-regression", dataset_id="changed-dataset",
        input_hash="test-snapshot", result_refs={}, solver={"profile": "test"},
        source_hashes={k: hashlib.sha256(v).hexdigest() for k, v in sources.items()},
        files={"solution.csv": hashlib.sha256(solution).hexdigest()}, validators={"cutting_official": {"passed": True}})
    return manifest, sources, solution


def test_semantic_publishing_guard_detects_profit_and_wrong_numbers_without_csv_changes():
    manifest, sources, solution = tiny_run()
    value = from_files(manifest, sources, solution)
    assert value.cutting.coverage_percent == "50.0000000"
    assert value.cutting.replacement_value_tg == "0.60"
    assert value.cutting.fully_covered_orders == 0
    assert value.official_closed_acceptance is False
    assert verify_identity(value, manifest) == value
    with pytest.raises(ValueError, match="accepted cohort"):
        verify_identity(value, manifest | {"run_id": "other-cohort"})
    assert check_summary("Header\n" + value.readme_summary, value)[0] == "ready"
    assert check_summary(value.readme_summary.replace("; ", ";\n"), value)[0] == "ready"
    changed_meaning = value.readme_summary.replace("Оценка замещения материала:", "Прибыль компании:")
    assert check_summary(changed_meaning, value)[0] == "mismatch"
    assert check_summary(value.readme_summary.replace("50,0000000%", "95%"), value)[0] == "mismatch"
    assert check_summary("No verified numbers", value)[0] == "needs_review"
    with pytest.raises(ValueError, match="Source bytes"):
        from_files(manifest, sources | {"materials": sources["materials"].replace(b"1000", b"9000")}, solution)


def test_real_historical_accepted_csv_is_recomputed_not_copied_from_readme():
    root = Path(__file__).resolve().parents[2]
    directory = root / "docs/release/audit/final-series-ab5b44a/selected/downloaded"
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    inputs = root / "inputs/PACK_for_teams/1_ostatki"
    sources = {kind: (inputs / filename).read_bytes() for kind, filename in dict(
        materials="materials.csv", orders="orders_open.csv", stock="stock_open.csv").items()}
    value = from_files(manifest, sources, (directory / "solution.csv").read_bytes())
    assert value.cutting.coverage_percent == "59.1766821"
    assert (value.cutting.covered_parts, value.cutting.total_parts) == (202, 298)
    assert (value.cutting.fully_covered_orders, value.cutting.total_orders) == (43, 110)
    assert value.cutting.replacement_value_tg == "1020962.65"
    assert value.cutting.free_original_remnants == 54
