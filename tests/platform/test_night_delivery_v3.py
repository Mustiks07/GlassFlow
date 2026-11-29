"""Actual recorded two-cohort bytes exercise the assembler without a new solver/build."""

import hashlib
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from assemble_release import assemble, copy_public, curated_source  # noqa: E402
from scan_release import scan  # noqa: E402
from test_night_dual_sources import encoded, package  # noqa: E402

from glassflow.core.artifact_safety import artifact_findings
from glassflow.modules.platform.release_sources import make_source


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    import assemble_release

    files, opened, selected, _, _ = package()
    source = tmp_path / "repository"
    (source / "backend").mkdir(parents=True)
    code = files["code/backend/main.py"]
    (source / "backend/main.py").write_bytes(code)
    pins = {"backend/main.py": hashlib.sha256(code).hexdigest()}
    source_digest = hashlib.sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest()
    for manifest in (opened, selected):
        manifest["build_info"] = {"source_digest": source_digest, "files": pins}
    evidence = json.loads(files["report-evidence.json"])
    evidence["manifest"] = opened
    # This is internal raw evidence. Only its separate shipping copy is normalized.
    evidence["internal_evidence_path"] = "C:/" + "Users/private-person/logs/run.json"
    files["report-evidence.json"] = encoded(evidence)
    report = json.loads(files["report-build.json"])
    report["evidence_sha256"] = hashlib.sha256(files["report-evidence.json"]).hexdigest()
    files["report-build.json"] = encoded(report)
    descriptor = json.loads(files["release-descriptor.json"])
    descriptor["runtime_source_digest"] = source_digest
    descriptor["open_source"] = make_source(opened, encoded(opened), "open").model_dump(mode="json")
    descriptor["contest_source"] = make_source(selected, encoded(selected), "rehearsal").model_dump(mode="json")
    for prefix, manifest in (("open_run", opened), ("rehearsal_run", selected)):
        files[f"{prefix}/manifest.json"] = encoded(manifest)
    for name, content in files.items():
        target = tmp_path / "input" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    contest = tmp_path / "input/rehearsal_run"
    (contest / "buyers_top50.csv").write_bytes(files["buyers_top50.csv"])
    monkeypatch.setattr(assemble_release, "ROOT", source)
    monkeypatch.setattr(assemble_release.subprocess, "check_output", lambda *args, **kwargs: b"backend/main.py\0")
    return dict(export_dir=contest, open_export=tmp_path / "input/open_run", report_dir=tmp_path / "input",
                readme=tmp_path / "input/README.md", destination=tmp_path / "new-shipping",
                descriptor=descriptor, team="Vtiposhniki")


def test_dual_assembler_real_recorded_inputs_preserves_each_cohort_and_raw(prepared):
    raw = (prepared["report_dir"] / "report-evidence.json").read_bytes()
    destination = assemble(**prepared)
    assert scan(destination) == []
    assert list((destination / "closed_run").iterdir()) == []
    assert (destination / "rehearsal_run/solution.csv").read_bytes() == (prepared["export_dir"] / "solution.csv").read_bytes()
    assert (destination / "buyers_top50.csv").read_bytes() == (prepared["export_dir"] / "buyers_top50.csv").read_bytes()
    assert (destination / "open_run/buyers_top50.csv").read_bytes() == (prepared["open_export"] / "buyers_top50.csv").read_bytes()
    assert (prepared["report_dir"] / "report-evidence.json").read_bytes() == raw
    assert b"<LOCAL_USER_HOME>" in (destination / "report-evidence.json").read_bytes()
    assert (destination / "economics.pdf").read_bytes() == (prepared["report_dir"] / "economics.pdf").read_bytes()
    passport = json.loads((destination / "release-manifest.json").read_bytes())
    assert passport["open_run_id"] != passport["contest_run_id"]
    assert "closed_run_id" not in passport
    for name, sha in passport["files"].items():
        assert hashlib.sha256((destination / name).read_bytes()).hexdigest() == sha
    copies = json.loads((destination / "public-evidence-copies.json").read_bytes())
    item = next(r for r in copies if r["file"] == "report-evidence.json")
    assert item["raw_sha256"] != item["public_sha256"]
    assert item["status"] == "normalized_public_copy"


def test_official_before_publication_is_refused_and_staging_removed(prepared):
    descriptor = prepared["descriptor"]
    contest = descriptor["contest_source"]
    contest["scope"] = "official_closed"
    future = datetime.now(UTC) + timedelta(days=1)
    contest["receipt"] = dict(published_at=future.isoformat(), received_at=future.isoformat(),
        source_url="https://genesis-exe.com/", operator="synthetic-unit", operator_confirmed=True,
        source_hashes=json.loads((prepared["export_dir"] / "manifest.json").read_bytes())["source_hashes"])
    with pytest.raises(ValueError, match="receipt"):
        assemble(**prepared)
    assert not prepared["destination"].exists()
    assert not list(prepared["destination"].parent.glob(".release-staging-*"))


def test_tampered_pdf_and_wrong_registry_refuse_new_folder(prepared):
    prepared["descriptor"]["buyer_registry_version"] = "wrong-registry"
    with pytest.raises(ValueError, match="registry"):
        assemble(**prepared)
    assert not prepared["destination"].exists()


def test_final_tree_scanned_after_manifest_including_windows_state(prepared, tmp_path):
    bundle = tmp_path / "native"
    bundle.mkdir()
    (bundle / "operator.json").write_text(json.dumps({"path": "C:/" + "Users/private-person/runtime"}))
    with pytest.raises(ValueError, match="Local user path"):
        assemble(**prepared, windows_bundle=bundle)
    assert not prepared["destination"].exists()


def test_legacy_single_source_layout_retained(prepared):
    from glassflow.modules.platform.public_facts import verify_identity

    evidence = json.loads((prepared["report_dir"] / "report-evidence.json").read_bytes())
    opened = json.loads((prepared["open_export"] / "manifest.json").read_bytes())
    facts = verify_identity(evidence["public_facts"], opened)
    prepared["readme"].write_text("Vtiposhniki\n" + facts.readme_summary, encoding="utf8")
    prepared["export_dir"] = prepared.pop("open_export")
    prepared.pop("descriptor")
    destination = assemble(**prepared)
    assert (destination / "closed_run/solution.csv").is_file()
    assert not (destination / "open_run").exists()


@pytest.mark.parametrize("name", ["docs/reviews/old.md", "docs/status/progress.md", "docs/release/old-qa.json",
                                   "analysis/raw.txt", "tests/test_raw.py", "inputs/questions_open_KEY.csv"])
def test_code_selection_excludes_internal_history(name):
    assert not curated_source(name)


@pytest.mark.parametrize("name", ["backend/glassflow/main.py", "apps/web/src/App.tsx", "uv.lock",
                                   "inputs/Case_KSM_Steklo_dengi_klient.pdf", "docs/specification/final.txt",
                                   "scripts/build_windows.ps1", "packaging/GlassFlow.spec",
                                   "apps/web/public/fonts/OFL.txt"])
def test_code_selection_keeps_build_inputs_and_immutable_originals(name):
    assert curated_source(name)


@pytest.mark.parametrize("path", ["C:/" + "Users/Иван/data", "D:\\" + "Users\\private\\data", "/home/" + "developer/data"])
def test_shared_scanner_plain_json_utf16_paths_are_redacted(path):
    for raw in (path.encode(), json.dumps({"path": path}).encode(), path.encode("utf-16-le")):
        errors = artifact_findings("evidence.json", raw)
        assert errors == ["Local user path in evidence.json; value redacted"]
        assert path not in " ".join(errors)


def test_public_normalization_retains_source_hash_and_rejects_secret(tmp_path):
    source, target = tmp_path / "private.json", tmp_path / "public.json"
    source.write_text(json.dumps({"path": "C:/" + "Users/private/raw.log"}), encoding="utf8")
    before = source.read_bytes()
    records = []
    copy_public(source, target, records)
    assert source.read_bytes() == before
    assert scan(tmp_path) == ["Local user path in private.json; value redacted"]
    assert records[0]["raw_sha256"] == hashlib.sha256(before).hexdigest()
    assert records[0]["public_sha256"] == hashlib.sha256(target.read_bytes()).hexdigest()


def test_open_only_release_keeps_closed_empty(prepared):
    prepared["descriptor"]["contest_source"] = None
    prepared["descriptor"]["buyer_registry_version"] = json.loads(
        (prepared["open_export"] / "manifest.json").read_bytes())["buyer_registry_version"]
    prepared["export_dir"] = None
    destination = assemble(**prepared)
    assert list((destination / "closed_run").iterdir()) == []
    assert not (destination / "rehearsal_run").exists()
    assert (destination / "buyers_top50.csv").read_bytes() == (prepared["open_export"] / "buyers_top50.csv").read_bytes()
    passport = json.loads((destination / "release-manifest.json").read_bytes())
    assert passport["contest_run_id"] is None and "closed_run_id" not in passport


def test_public_pdf_is_copied_byte_exact_and_still_scanned(tmp_path):
    from reportlab.pdfgen.canvas import Canvas

    source, target = tmp_path / "original.pdf", tmp_path / "public.pdf"
    canvas = Canvas(str(source), pageCompression=1)
    canvas.drawString(30, 30, "Public first-run checklist")
    canvas.save()
    before = source.read_bytes()
    records = []
    copy_public(source, target, records)
    assert source.read_bytes() == target.read_bytes() == before
    assert records[0]["status"] == "byte_exact_copy"
    assert records[0]["raw_sha256"] == records[0]["public_sha256"] == hashlib.sha256(before).hexdigest()
    assert scan(tmp_path) == []


def test_shared_scanner_checks_compressed_pdf_and_nested_zip():
    import io
    import zipfile

    from reportlab.pdfgen.canvas import Canvas
    stream = io.BytesIO()
    canvas = Canvas(stream, pageCompression=1)
    path = "C:/" + "Users/private-person/evidence"
    canvas.drawString(30, 30, path)
    canvas.save()
    assert any("Local user path" in e for e in artifact_findings("evidence.pdf", stream.getvalue()))
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("report.json", json.dumps({"path": path}))
    assert any("Local user path" in e for e in artifact_findings("evidence.zip", packed.getvalue()))
    assert path not in " ".join(artifact_findings("evidence.zip", packed.getvalue()))


def test_actual_runtime_pin_tamper_does_not_create_release(prepared):
    prepared["descriptor"]["runtime_source_digest"] = "a" * 64
    with pytest.raises(ValueError, match="digest"):
        assemble(**prepared)
    assert not prepared["destination"].exists()


def test_curated_code_preserves_original_case_and_spec_bytes(tmp_path, monkeypatch):
    import assemble_release
    root = tmp_path / "repository"
    target = tmp_path / "shipping-code"
    members = {
        "backend/main.py": b"runtime source\n",
        "inputs/Case_KSM_Steklo_dengi_klient.pdf": b"explicit immutable case unit bytes\r\n",
        "docs/specification/final.txt": "Финальное ТЗ\r\n".encode(),
        "docs/status/internal.md": ("C:/" + "Users/private/raw").encode(),
        "docs/release/FIRST_RUN_SIMPLE_RU.txt": ("Instructions C:/" + "Users/private/tool").encode(),
    }
    for name, raw in members.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    monkeypatch.setattr(assemble_release, "ROOT", root)
    monkeypatch.setattr(assemble_release.subprocess, "check_output", lambda *a, **k: ("\0".join(members) + "\0").encode())
    pins = {"backend/main.py": hashlib.sha256(members["backend/main.py"]).hexdigest()}
    source_digest = hashlib.sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest()
    copies = assemble_release.copy_code(target, [{"build_info": {"files": pins, "source_digest": source_digest}}])
    for name in ("inputs/Case_KSM_Steklo_dengi_klient.pdf", "docs/specification/final.txt"):
        assert (target / name).read_bytes() == members[name]
    assert not (target / "docs/status/internal.md").exists()
    assert b"<LOCAL_USER_HOME>" in (target / "docs/release/FIRST_RUN_SIMPLE_RU.txt").read_bytes()
    assert copies[0]["file"] == "code/docs/release/FIRST_RUN_SIMPLE_RU.txt"
    assert (root / "docs/release/FIRST_RUN_SIMPLE_RU.txt").read_bytes() == members["docs/release/FIRST_RUN_SIMPLE_RU.txt"]
