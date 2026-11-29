"""Assemble a new guarded shipping folder from accepted immutable OPEN/CONTEST sources."""

import argparse
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath

from pypdf import PdfReader
from scan_release import scan

from glassflow.core.artifact_safety import artifact_findings, normalized_public_text
from glassflow.modules.platform.exports import SCHEMAS

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DOCS = {
    "docs/release/FIRST_RUN_SIMPLE_RU.txt", "docs/release/TEAMMATE_ACCEPTANCE_RU.md",
    "docs/release/frontend-licenses.json", "docs/release/python-licenses.json",
    "docs/architecture/CONTRACTS.md", "docs/architecture/API_OPERATIONS.md",
    "docs/architecture/NIGHT_RELEASE_CONTRACT.md",
    "docs/release/MORNING_RUN_V3_RU.md", "docs/release/MORNING_CHECKLIST_ONE_PAGE_RU.txt",
    "docs/release/MORNING_CHECKLIST_ONE_PAGE_RU.pdf", "docs/economics/NIGHT_V3_SCENARIO_ASSUMPTIONS.json",
}
BUILD_SCRIPTS = {
    "assemble_release.py", "scan_release.py", "build_windows.ps1", "build_reports.py",
    "export_openapi.py", "license_inventory.py", "smoke_frozen.py", "verify_portable_archive.py",
    "package_working_build.py", "night_rehearsal.py", "post_acceptance.py", "audit_final_series.py",
}
ROOT_FILES = {
    "uv.lock", "pnpm-lock.yaml", "pyproject.toml", "package.json", "pnpm-workspace.yaml",
    ".python-version", ".node-version", ".gitattributes", ".gitignore",
}


def digest(content):
    return hashlib.sha256(content).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def verify_export(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf8"))
    if manifest.get("status") != "ready" or manifest.get("errors"):
        raise ValueError("Five-file same-run export is not ready")
    if any(p.get("synthetic") for p in manifest.get("module_provenance", {}).values() if isinstance(p, dict)):
        raise ValueError("Synthetic domain fixtures cannot be released")
    if set(manifest["files"]) != set(SCHEMAS):
        raise ValueError("Missing required CSVs or extra schema")
    if manifest.get("validators", {}).get("cutting_official", {}).get("passed") is not True:
        raise ValueError("Actual official cutting validation required")
    for name, fields in SCHEMAS.items():
        content = (directory / name).read_bytes()
        if digest(content) != manifest["files"][name] or content.startswith(b"\xef\xbb\xbf"):
            raise ValueError(f"Changed bytes or BOM: {name}")
        reader = csv.DictReader(io.StringIO(content.decode("utf8"), newline=""), strict=True)
        if reader.fieldnames != fields:
            raise ValueError(f"Wrong exact schema: {name}")
        rows = list(reader)
        if ((name == "sale_cards.csv" and len(rows) != 5)
                or (name == "picks.csv" and (len(rows) != 25 or len({r['app_id'] for r in rows}) != 25))
                or (name == "buyers_top50.csv" and len(rows) != 50)):
            raise ValueError(f"Wrong row count or duplicate identity: {name}")
    return manifest


def curated_source(name):
    """Explicit build inputs, never the historical tracked documentation tree."""
    path = PurePosixPath(name)
    if (not name or "_KEY." in name or any(p in {"node_modules", "__pycache__", ".git"} for p in path.parts)
            or any(p.startswith(".env") for p in path.parts)
            or ".test." in name or ".spec." in name and not name.startswith("packaging/")):
        return False
    return (name in ROOT_FILES or name in PUBLIC_DOCS
            or name.startswith(("backend/", "apps/web/src/", "apps/web/public/", "packages/contracts/",
                                "packaging/", "inputs/", "docs/specification/", "data/buyers/"))
            or (path.parent.as_posix() == "apps/web" and path.suffix in {".json", ".ts", ".html"})
            or (path.parent.as_posix() == "scripts" and path.name in BUILD_SCRIPTS)
            or path.name.upper().startswith(("LICENSE", "NOTICE", "COPYING")))


def public_json(value):
    if isinstance(value, str):
        return normalized_public_text(value)
    if isinstance(value, list):
        return [public_json(v) for v in value]
    if isinstance(value, dict):
        return {k: public_json(v) for k, v in value.items()}
    return value


def copy_public(source, target, records):
    """Publish an independently hashed copy while preserving original internal bytes."""
    raw = source.read_bytes()
    if source.suffix.lower() == ".pdf":
        raw_public = raw
    elif source.suffix.lower() == ".json":
        original = json.loads(raw)
        value = public_json(original)
        if value != original:
            raw_public = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf8")
        else:
            raw_public = raw
    else:
        text = raw.decode("utf8")
        normalized = normalized_public_text(text)
        raw_public = normalized.encode("utf8") if text != normalized else raw
    target.write_bytes(raw_public)
    records.append(dict(file=target.name, raw_sha256=digest(raw), public_sha256=digest(raw_public),
                        status="normalized_public_copy" if raw != raw_public else "byte_exact_copy"))


def copy_code(destination, manifests):
    destination.mkdir()
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode("utf8").split("\0")
    copies = []
    for name in tracked:
        if not curated_source(name):
            continue
        source, target = ROOT / name, destination / name
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"Tracked source missing or linked: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if name in PUBLIC_DOCS:
            copy_public(source, target, copies)
            copies[-1]["file"] = "code/" + name
        else:
            shutil.copy2(source, target)
    production = ROOT / "apps/web/dist"
    if production.is_dir():
        shutil.copytree(production, destination / "apps/web/dist", symlinks=True)
    for manifest in manifests:
        stamp = manifest.get("build_info", {})
        pinned = stamp.get("files")
        if not pinned:
            runtime = sorted([*destination.joinpath("backend").rglob("*.py"),
                              *destination.joinpath("apps/web/dist").rglob("*")])
            pinned = {p.relative_to(destination).as_posix(): digest(p.read_bytes()) for p in runtime if p.is_file()}
        for name, expected in pinned.items():
            member = PurePosixPath(name)
            if member.is_absolute() or ".." in member.parts or "\\" in name:
                raise ValueError("Unsafe pinned source path")
            current = destination / name
            if not current.is_file() or digest(current.read_bytes()) != expected:
                raise ValueError(f"Code/assets differ from the actual run: {name}")
        if digest(json.dumps(pinned, sort_keys=True).encode()) != stamp.get("source_digest"):
            raise ValueError("Shipping runtime source digest differs from accepted runtime")
    return copies


def verify_reports(report_dir, opened, examples, readme_text, team, descriptor=None, contest=None):
    report = json.loads((report_dir / "report-build.json").read_text(encoding="utf8"))
    raw_evidence = (report_dir / "report-evidence.json").read_bytes()
    evidence = json.loads(raw_evidence)
    if (report.get("visual_review") != "passed" or report.get("status") == "synthetic_layout_preview"
            or evidence.get("synthetic")):
        raise ValueError("Actual PDF visual review required; previews cannot be released")
    if report.get("evidence_sha256") and report["evidence_sha256"] != digest(raw_evidence):
        raise ValueError("Report evidence changed since review")
    if report.get("examples", {}).get("run_id") != examples["run_id"]:
        raise ValueError("Examples PDF must name its declared actual run")
    if evidence.get("manifest") != examples:
        raise ValueError("Examples evidence must bind the declared source manifest")
    for name in ("economics.pdf", "examples.pdf"):
        if digest((report_dir / name).read_bytes()) != report["files"][name]:
            raise ValueError(f"PDF changed since review: {name}")
    reader = PdfReader(report_dir / "economics.pdf")
    if len(reader.pages) != 1:
        raise ValueError("Economics must be one page")
    from glassflow.modules.platform.public_facts import check_summary, verify_identity
    if "public_facts" not in evidence:
        raise ValueError("Export actual OPEN public-facts into report evidence")
    facts = verify_identity(evidence["public_facts"], opened)
    if "economic_projection" in evidence:
        from glassflow.modules.platform.economic_projections import for_manifest
        projection = for_manifest(evidence["economic_projection"], opened, facts)
        text = reader.pages[0].extract_text().replace("\n", "")
        if (report.get("economics_mode") != "explicit_assumptions"
                or report.get("economics") != projection.results.model_dump(mode="json")
                or projection.result_hash not in text or "НЕ ИЗМЕРЕННЫЙ ЭФФЕКТ" not in text):
            raise ValueError("Scenario economics must be explicitly labelled and bound to OPEN")
    else:
        from glassflow.contracts.economics import EconomicInputs
        from glassflow.modules.platform.economics import serialized_result
        inputs = EconomicInputs.model_validate(evidence["economics"])
        if (inputs.measurement_status != "supplied_measurements"
                or report.get("economics") != serialized_result(inputs.model_dump(mode="json"))):
            raise ValueError("Measured economics requires actual supplied measurements")
    if team not in readme_text or any(marker in readme_text for marker in (
            "TEAM_NAME_REQUIRED", "NOT FOR RELEASE", "имя команды неизвестно")):
        raise ValueError("Final reviewed README with team name required")
    if descriptor:
        from glassflow.modules.platform.release_sources import check_scoped_summary
        check_scoped_summary(readme_text, facts, "open")
        if descriptor.contest_source:
            selected = verify_identity(evidence["contest_public_facts"], examples if descriptor.examples_source == "contest"
                                       else contest)
            check_scoped_summary(readme_text, selected, "contest")
    elif check_summary(readme_text, facts)[0] != "ready":
        raise ValueError("README values and material-value meaning must match accepted public facts")
    return report, evidence


def assemble(export_dir, report_dir, readme, destination, team, windows_bundle=None, *,
             descriptor=None, open_export=None):
    """Legacy single-run callers retain their layout; dual callers declare both roles."""
    if not team.strip():
        raise ValueError("Actual team name required")
    if destination.exists():
        raise ValueError("Destination already exists; choose a new version, never replace final user artifacts")
    selected = verify_export(export_dir) if export_dir is not None else None
    opened = verify_export(open_export) if open_export else selected
    if opened is None:
        raise ValueError("Accepted OPEN export required")
    if descriptor is not None:
        from glassflow.contracts.release import ReleaseDescriptor
        from glassflow.modules.platform.release_sources import common_runtime
        descriptor = ReleaseDescriptor.model_validate_json(descriptor.read_bytes()) if isinstance(descriptor, Path) else ReleaseDescriptor.model_validate(descriptor)
        if open_export is None:
            raise ValueError("Dual-source release requires explicit --open-export")
        if bool(descriptor.contest_source) != bool(selected):
            raise ValueError("CONTEST descriptor and export must both be present or absent")
        common_runtime(descriptor, opened, selected)
    examples = selected if descriptor and descriptor.examples_source == "contest" else opened
    text = readme.read_text(encoding="utf8")
    report, evidence = verify_reports(report_dir, opened, examples, text, team, descriptor, selected)
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".release-staging-", dir=destination.parent))
    try:
        (staging / "closed_run").mkdir()
        if descriptor:
            from glassflow.modules.platform.release_sources import manifest_for_source, source_prefix
            pairs = [("open", descriptor.open_source, open_export or export_dir, opened)]
            if selected:
                pairs.append(("contest", descriptor.contest_source, export_dir, selected))
            source_files = {}
            for role, source, directory, manifest in pairs:
                prefix = source_prefix(role, source)
                (staging / prefix).mkdir(exist_ok=True)
                for name in [*SCHEMAS, "manifest.json"]:
                    member = "buyers_top50.csv" if role == "contest" and name == "buyers_top50.csv" else f"{prefix}/{name}"
                    content = (directory / name).read_bytes()
                    source_files[member] = content
                    (staging / member).write_bytes(content)
                manifest_for_source(source_files, source, role, manifest)
            if not selected:
                shutil.copy2((open_export or export_dir) / "buyers_top50.csv", staging / "buyers_top50.csv")
            write_json(staging / "release-descriptor.json", descriptor.model_dump(mode="json"))
        else:
            for name in SCHEMAS:
                target = staging / name if name == "buyers_top50.csv" else staging / "closed_run" / name
                shutil.copy2(export_dir / name, target)
            shutil.copy2(export_dir / "manifest.json", staging / "closed_run/manifest.json")
        for name in ("economics.pdf", "examples.pdf"):
            shutil.copy2(report_dir / name, staging / name)
        shutil.copy2(readme, staging / "README.md")
        records = []
        copy_public(report_dir / "report-evidence.json", staging / "report-evidence.json", records)
        public_report = public_json(report)
        public_report["evidence_sha256"] = digest((staging / "report-evidence.json").read_bytes())
        write_json(staging / "report-build.json", public_report)
        records.append(dict(file="report-build.json", raw_sha256=digest((report_dir / "report-build.json").read_bytes()),
                            public_sha256=digest((staging / "report-build.json").read_bytes()), status="public_copy"))
        records.extend(copy_code(staging / "code", [opened] + ([selected] if selected else [])))
        if windows_bundle:
            shutil.copytree(windows_bundle, staging / "GlassFlow-Windows", symlinks=True)
        write_json(staging / "public-evidence-copies.json", records)
        hashes = {p.relative_to(staging).as_posix(): digest(p.read_bytes()) for p in staging.rglob("*") if p.is_file()}
        passport = dict(run_id=selected["run_id"] if selected else opened["run_id"], team=team,
                        data_scope=evidence.get("scope", "not_declared"), economics_mode=report.get("economics_mode", "measured"),
                        official_acceptance="not_run_by_this_assembler", files=hashes,
                        submission="not_run", guest_download="not_run")
        if descriptor:
            passport.update(open_run_id=opened["run_id"], contest_run_id=selected["run_id"] if selected else None,
                            examples_source=descriptor.examples_source, economics_source="open")
            if descriptor.contest_source and descriptor.contest_source.scope == "official_closed":
                passport["closed_run_id"] = selected["run_id"]
        write_json(staging / "release-manifest.json", passport)
        problems = scan(staging)
        if problems:
            raise ValueError("\n".join(problems))
        # Recheck exact final bytes including the public normalization metadata and final manifest.
        for name, expected in hashes.items():
            if digest((staging / name).read_bytes()) != expected:
                raise ValueError(f"Shipping file changed during assembly: {name}")
        if artifact_findings("release-manifest.json", (staging / "release-manifest.json").read_bytes()):
            raise ValueError("Unsafe final release manifest")
        if staging.resolve().parent != destination.parent.resolve():
            raise ValueError("Unsafe staging path")
        os.replace(staging, destination)
    except BaseException:
        if staging.resolve().parent == destination.parent.resolve() and staging.name.startswith(".release-staging-"):
            shutil.rmtree(staging, ignore_errors=True)
        raise
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--export", type=Path, help="CONTEST export (or legacy single-run export)")
    parser.add_argument("--open-export", type=Path, help="Immutable OPEN monthly export")
    parser.add_argument("--descriptor", type=Path, help="Versioned dual-source release descriptor")
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--readme", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--team", required=True)
    parser.add_argument("--windows-bundle", type=Path)
    args = parser.parse_args()
    if not args.descriptor and (args.open_export or not args.export):
        parser.error("Legacy requires --export; dual-source requires --descriptor and --open-export")
    print(assemble(args.export, args.reports, args.readme, args.output, args.team, args.windows_bundle,
                   descriptor=args.descriptor, open_export=args.open_export))
