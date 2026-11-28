"""Read-only review of existing frozen-runtime evidence; never starts native/solver/model.

The independent output is separate. Physical data are synthetic operator acknowledgements,
and first-generation creation snapshots are not summed with later available inventory.
"""

import argparse
import csv
import hashlib
import io
import json
import sqlite3
from decimal import Decimal
from pathlib import Path


def sha(value):
    return hashlib.sha256(value).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def read(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--physical", default="physical/report.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    evidence = root / "docs/release/next-stage/runtime-92beb00"
    stamp = read(root / "dist/GlassFlow/_internal/glassflow/build-info.json")
    physical, smoke, protocol = (read(evidence / name) for name in (args.physical, "frozen-smoke.json", "protocol/report.json"))
    errors, limits = [], []
    expected_commit = "92beb00ba8f7848c9a6cf95f6d22285eaa8c1098"
    expected_exe = "3970e6a2ff03bf30e73fbc31266f16e5618d9d1639319b3fe53831efac7b822e"
    expected_digest = "81f440abd90e59f5598e002a5928c70ad565226497e99d4267632a9dfa3a95ab"
    actual_exe = sha((root / "dist/GlassFlow/GlassFlow.exe").read_bytes())
    if actual_exe != expected_exe or smoke["exe_sha256"] != actual_exe or physical["executable_sha256"] != actual_exe:
        errors.append("Executable byte hash mismatch")
    if stamp["commit"] != expected_commit or stamp["source_digest"] != expected_digest:
        errors.append("Frozen build identity mismatch")
    if sha(json.dumps(stamp["files"], sort_keys=True).encode()) != stamp["source_digest"]:
        errors.append("Build source digest does not cover its file map")
    if physical["runtime"] != stamp or protocol["runtime"] != stamp:
        errors.append("Physical/protocol runtime differs from actual build stamp")
    if (smoke["build_commit"], smoke["runtime_source_digest"]) != (expected_commit, expected_digest):
        errors.append("Native smoke runtime differs")
    checked_sources = []
    for name, digest in stamp["files"].items():
        path = root / name
        same = path.is_file() and sha(path.read_bytes()) == digest
        checked_sources.append(dict(path=name, equal=same))
        if not same:
            errors.append(f"Current source/asset byte mismatch: {name}")
    for name, digest in smoke["frozen_web_assets"].items():
        bundled = root / "dist/GlassFlow/_internal/apps/web/dist" / name.lstrip("/")
        if sha(bundled.read_bytes()) != digest or stamp["files"]["apps/web/dist" + name] != digest:
            errors.append(f"Frozen browser asset mismatch: {name}")
    if not (physical["status"] == protocol["status"] == "passed" and smoke["status"] == "passed_on_build_machine"):
        errors.append("A source report does not declare a successful bounded run")
    if not physical["partial_before"] == physical["after_forced_restart"] == physical["after_backup_restore"]:
        errors.append("Partial history differs after forced restart/restore")
    if physical.get("harness_sha256") and sha((root / "scripts/verify_physical_native.py").read_bytes()) != physical["harness_sha256"]:
        errors.append("Physical harness source differs from its recorded SHA")
    data_name = Path(args.physical).parts[0] + "-92beb00-data"
    backup_path = root / ".qa" / data_name / "backups" / (physical["backup"]["backup_id"] + ".db")
    backup_check = dict(path=str(backup_path), available=backup_path.exists())
    if backup_path.exists():
        backup_check["sha256"] = sha(backup_path.read_bytes())
        if backup_check["sha256"] != physical["backup"]["sha256"]:
            errors.append("Canonical backup archive byte hash mismatch")
        with sqlite3.connect(backup_path.as_uri() + "?mode=ro", uri=True) as connection:
            backup_check["integrity"] = connection.execute("PRAGMA integrity_check").fetchone()[0]
            version, raw = connection.execute("SELECT version,data FROM platform_objects WHERE dataset_id=? AND kind='cut_execution_progress' AND id=?",
                (physical["dataset_id"], physical["execution_ref"])).fetchone()
            restored_progress = {"version": version, **json.loads(raw)}
            backup_check["partial_progress_equals_report"] = restored_progress == physical["partial_before"]["progress"]
        if backup_check["integrity"] != "ok" or not backup_check["partial_progress_equals_report"]:
            errors.append("Read-only backup integrity/progress mismatch")
    else:
        limits.append("Backup archive bytes were not available at the expected private data path; report assertion only.")
    if not (physical["physical_fabrication"].startswith("not_run") and physical["human_measurements"] == "not_run"
            and physical["clean_machine"].startswith("not_run") and physical["power_loss"] == "not_run"):
        errors.append("Physical run scope is overstated")
    records = physical["material_use_records"]
    if len(records) != 2 or len({r["usage_id"] for r in records}) != 2:
        errors.append("Two-generation receipt identity mismatch")
    for record in records:
        if sha(canonical(record["receipt"])) != record["receipt_hash"]:
            errors.append(f"Canonical receipt hash mismatch: {record['usage_id']}")
        if record["receipt"]["confirmation_id"] != record["usage_id"]:
            errors.append("Confirmation and usage identity differ")
    summary = physical["material_use_summary"]
    if (summary["confirmation_count"] != len(records) or set(summary["usage_ids"]) != {r["usage_id"] for r in records}
            or summary["actual_area_mm2"] != sum(r["receipt"]["assessment"]["actual_area_mm2"] for r in records)
            or Decimal(summary["actual_material_value_tg"]) != sum(Decimal(r["receipt"]["assessment"]["actual_material_value_tg"]) for r in records)):
        errors.append("Immutable ledger summary differs from individual receipts")
    first = physical.get("first_generation_child_after_creation", physical.get("first_generation_child"))
    second = physical.get("second_generation_child_final", physical.get("second_generation_child"))
    # Root dimensions are explicit synthetic input in the disclosed recorded protocol.
    parent_length, parent_width = 857, 613
    program = physical["partial_before"]["programs"][0]
    leaves = {"root": (0, 0, parent_length, parent_width)}
    seen, kerf_area = {"root"}, 0
    for operation in program["operations"]:
        node, a, b = operation["input_node"], operation["first_node"], operation["second_node"]
        assert node in leaves and a not in seen and b not in seen and a != b
        x, y, w, h = leaves.pop(node)
        c, kerf = operation["coordinate_mm"], program["profile"]["kerf_mm"]
        if operation["axis"] == "x":
            assert x < c < x+w-kerf
            leaves[a], leaves[b] = (x,y,c-x,h), (c+kerf,y,x+w-c-kerf,h)
            kerf_area += kerf*h
        else:
            assert y < c < y+h-kerf
            leaves[a], leaves[b] = (x,y,w,c-y), (x,c+kerf,w,y+h-c-kerf)
            kerf_area += kerf*w
        seen.update((a,b))
    part_leaves = set(program["part_leaf_ids"].values())
    manufactured = sum(w*h for key, (_,_,w,h) in leaves.items() if key in part_leaves)
    offcuts = sum(w*h for key, (_,_,w,h) in leaves.items() if key not in part_leaves)
    if manufactured + offcuts + kerf_area != parent_length*parent_width:
        errors.append("Independent physical cut replay does not conserve parent area")
    first_area = first["dimensions"]["length_mm"] * first["dimensions"]["width_mm"]
    second_area = second["dimensions"]["length_mm"] * second["dimensions"]["width_mm"]
    if first["parent_remnant_id"] != "NX-R73" or second["parent_remnant_id"] != first["remnant_id"] or first["original"] or second["original"]:
        errors.append("Child genealogy/original flags mismatch")
    second_receipt = next(r for r in records if first["remnant_id"] in r["receipt"]["assessment"]["scope"]["remnant_versions"])
    second_part_area = second_receipt["receipt"]["assessment"]["actual_area_mm2"]
    if first_area < second_area + second_part_area:
        errors.append("Second generation exceeds physical parent balance")
    if "first_generation_child_final" in physical:
        if physical["first_generation_child_final"]["status"] != "consumed" or second["status"] != "available":
            errors.append("Final generation states differ from receipts")
    else:
        limits.append("Physical v1 first child is an available/version0 creation snapshot, not end-state inventory; second receipt confirms its subsequent consumption.")
    downloads = []
    for section, directory in ((protocol, "downloaded"), (protocol["partial_failure"], "partial-downloaded"),
                               (protocol["cancelled_partial"], "cancelled-downloaded")):
        for name, meta in section["downloads"].items():
            path = evidence / "protocol" / directory / name
            raw = path.read_bytes()
            assert sha(raw) == meta["sha256"] and len(raw) == meta["bytes"], name
            if name.endswith(".csv"):
                assert not raw.startswith(b"\xef\xbb\xbf")
                rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
                assert len(rows) == meta["rows"]
            downloads.append(dict(path=str(path.relative_to(root)), sha256=sha(raw), bytes=len(raw)))
    complete = evidence / "protocol/downloaded"
    orders = list(csv.DictReader(io.StringIO((evidence / "protocol/inputs/orders_open.csv").read_text(encoding="utf-8"))))
    stock = list(csv.DictReader(io.StringIO((evidence / "protocol/inputs/stock_open.csv").read_text(encoding="utf-8"))))
    solution = list(csv.DictReader(io.StringIO((complete / "solution.csv").read_text(encoding="utf-8"))))
    cards = list(csv.DictReader(io.StringIO((complete / "sale_cards.csv").read_text(encoding="utf-8"))))
    buyers = list(csv.DictReader(io.StringIO((complete / "buyers_top50.csv").read_text(encoding="utf-8"))))
    assert {r["part_id"] for r in orders} == {r["part_id"] for r in solution} and len(solution) == len(orders)
    original_ids, used = {r["remnant_id"] for r in stock}, {r["remnant_id"] for r in solution if r["remnant_id"] != "NEW"}
    buyer_names = {r["name"] for r in buyers}
    assert len(cards) == 5 and len(buyers) == len(buyer_names) == 50
    for card in cards:
        top3 = card["top3_buyers"].split(";")
        assert card["remnant_id"] in original_ids-used and len(set(top3)) == 3 and set(top3) <= buyer_names
    for name, digest in protocol["accepted_passport"]["files"].items():
        assert sha((complete / name).read_bytes()) == digest, name
    browser = read(evidence / "browser/report.json")
    assert browser["runtime"] == stamp
    suites = []
    for name in browser["suites"]:
        raw = read(evidence / "browser" / f"{name}-report.json")
        stats = raw["stats"]
        assert stats == browser["suites"][name] and not raw["errors"]
        assert stats["unexpected"] == stats["flaky"] == stats["skipped"] == 0
        suites.append(dict(name=name, passed=stats["expected"]))
    report = dict(schema="independent-readonly-native-artifact-review-v1", runtime_commit=expected_commit,
        exe_sha256=actual_exe, source_digest=stamp["source_digest"], source_asset_files_checked=len(checked_sources),
        checked_sources=checked_sources, receipt_hashes_checked=len(records),
        physical_balance=dict(parent_area_mm2=parent_length*parent_width, manufactured_first_mm2=manufactured,
            first_child_area_mm2=first_area, modelled_first_kerf_mm2=kerf_area,
            other_first_offcuts_unclassified_mm2=offcuts-first_area, second_part_area_mm2=second_part_area,
            second_child_area_mm2=second_area, second_unclassified_remainder_mm2=first_area-second_part_area-second_area),
        downloaded_files=downloads, browser_suites=suites, browser_passed=sum(s["passed"] for s in suites),
        protocol_observer_seconds=protocol["total_observer_seconds"], physical_report=args.physical,
        backup_readonly_check=backup_check,
        errors=errors, limits=limits+["Review read existing reports/binaries/source bytes; no app, solver, model or native run was started.",
            "Reported process kill is not power loss; operator acknowledgements are synthetic, not human glass fabrication.",
            "Partial/cancel exports remain partial; changed-input protocol is not a new official closed exam.",
            "Final 600s series, competition PDFs and clean-machine/human/live acceptance are outside these artifacts."])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps({k:report[k] for k in ("runtime_commit","source_asset_files_checked","receipt_hashes_checked","browser_passed","physical_balance","errors","limits")}))
    raise SystemExit(bool(errors))


if __name__ == "__main__":
    main()
