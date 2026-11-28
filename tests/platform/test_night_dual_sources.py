"""Release graph regressions using recorded real CSV/PDF bytes and unit source pins.

The one-file code pin below is an explicit unit fixture, not a native release claim.
Fresh native two-cohort acceptance is performed separately on the final executable.
"""

import hashlib
import io
import json
import zipfile
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from glassflow.contracts.release import OfficialInputReceipt, ReleaseDescriptor
from glassflow.modules.platform.public_facts import from_files
from glassflow.modules.platform.release_check import check_bundle
from glassflow.modules.platform.release_sources import make_source, scoped_summary

ROOT = Path(__file__).resolve().parents[2]
RECORDED = ROOT / "docs/release/next-stage/runtime-92beb00"


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def package():
    opened = RECORDED / "final-series/selected/downloaded"
    contest = RECORDED / "protocol/downloaded"
    reports = RECORDED / "final-series/reports"
    a = json.loads((opened / "manifest.json").read_text(encoding="utf-8"))
    b = json.loads((contest / "manifest.json").read_text(encoding="utf-8"))
    code = b"explicit unit source fixture\n"
    for manifest in (a, b):
        manifest["build_info"] = {"source_digest": "f" * 64,
                                  "files": {"backend/main.py": hashlib.sha256(code).hexdigest()}}
    facts_a = json.loads((RECORDED / "final-series/public-facts.json").read_text(encoding="utf-8"))
    inputs = RECORDED / "protocol/inputs"
    facts_b = from_files(b, {kind: (inputs / filename).read_bytes() for kind, filename in
                               {"materials": "materials.csv", "stock": "stock_open.csv", "orders": "orders_open.csv"}.items()},
                         (contest / "solution.csv").read_bytes())
    evidence = json.loads((reports / "report-evidence.json").read_text(encoding="utf-8"))
    evidence.update(manifest=a, contest_public_facts=facts_b.model_dump(mode="json"))
    files = {"code/backend/main.py": code,
             "open_run/manifest.json": encoded(a), "rehearsal_run/manifest.json": encoded(b),
             "report-evidence.json": encoded(evidence),
             "report-build.json": (reports / "report-build.json").read_bytes(),
             "economics.pdf": (reports / "economics.pdf").read_bytes(),
             "examples.pdf": (reports / "examples.pdf").read_bytes()}
    for manifest, directory, prefix in ((a, opened, "open_run"), (b, contest, "rehearsal_run")):
        for name in manifest["files"]:
            key = name if name == "buyers_top50.csv" and prefix == "rehearsal_run" else f"{prefix}/{name}"
            files[key] = (directory / name).read_bytes()
    from glassflow.contracts.public_facts import PublicRunFacts
    files["README.md"] = ("# Vtiposhniki\nOPEN — условный месяц. CONTEST — учебная репетиция.\n"
                          + scoped_summary(PublicRunFacts.model_validate(facts_a), "open") + "\n"
                          + scoped_summary(facts_b, "contest")).encode("utf-8")
    descriptor = ReleaseDescriptor(release_id="unit-two-real-cohorts", runtime_source_digest="f" * 64,
        buyer_registry_version=b["buyer_registry_version"],
        open_source=make_source(a, files["open_run/manifest.json"], "open"),
        contest_source=make_source(b, files["rehearsal_run/manifest.json"], "rehearsal"))
    files["release-descriptor.json"] = descriptor.model_dump_json().encode()
    return files, a, b, facts_a, facts_b


def zipped(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return out.getvalue()


def checked(files, a, b, facts_a, facts_b):
    return check_bundle(zipped(files), b, facts_b, open_manifest=a, open_public_facts=facts_a)


def test_two_distinct_recorded_cohorts_keep_open_economics_and_each_registry():
    files, a, b, fa, fb = package()
    assert a["source_hashes"]["orders"] != b["source_hashes"]["orders"]
    assert a["buyer_registry_version"] != b["buyer_registry_version"]
    original_economics = files["economics.pdf"]
    result = checked(files, a, b, fa, fb)
    assert result.files_coherent, [(row.name, row.status) for row in result.items]
    assert result.contest_accepted is False
    assert [(s.role, s.scope, s.run_id) for s in result.sources] == [
        ("open", "open", a["run_id"]), ("contest", "rehearsal", b["run_id"])]
    assert files["economics.pdf"] == original_economics


@pytest.mark.parametrize("target", ["rehearsal_run/solution.csv", "open_run/answers.csv",
    "buyers_top50.csv", "open_run/buyers_top50.csv", "economics.pdf", "examples.pdf", "code/backend/main.py"])
def test_each_role_rejects_a_changed_actual_member(target):
    files, a, b, fa, fb = package()
    files[target] += b"tampered"
    assert not checked(files, a, b, fa, fb).files_coherent


def test_wrong_open_projection_registry_and_declared_source_are_rejected():
    files, a, b, fa, fb = package()
    evidence = json.loads(files["report-evidence.json"])
    evidence["economic_projection"]["final_ref"] = "plan:wrong-dataset:wrong-plan:1"
    files["report-evidence.json"] = encoded(evidence)
    assert not checked(files, a, b, fa, fb).files_coherent
    files, a, b, fa, fb = package()
    descriptor = json.loads(files["release-descriptor.json"])
    descriptor["buyer_registry_version"] = a["buyer_registry_version"]
    files["release-descriptor.json"] = encoded(descriptor)
    assert not checked(files, a, b, fa, fb).files_coherent
    files, a, b, fa, fb = package()
    descriptor = json.loads(files["release-descriptor.json"])
    descriptor["contest_source"]["scope"] = "official_closed"
    files["release-descriptor.json"] = encoded(descriptor)
    assert not checked(files, a, b, fa, fb).files_coherent


def test_missing_trusted_open_identity_and_false_readme_meaning_are_rejected():
    files, a, b, fa, fb = package()
    assert not check_bundle(zipped(files), b, fb).files_coherent
    files["README.md"] = files["README.md"].replace("Оценка замещения материала".encode(), "Прибыль компании".encode())
    assert not checked(files, a, b, fa, fb).files_coherent


@pytest.mark.parametrize("status", [404, 409, 503])
def test_trusted_source_errors_are_visible_without_masking_system_failure(status):
    from glassflow.core.errors import AppError
    files, a, b, fa, fb = package()

    def unavailable(_):
        raise AppError(status, "SOURCE_UNAVAILABLE", "private operational detail")

    if status >= 500:
        with pytest.raises(AppError) as raised:
            check_bundle(zipped(files), b, fb, open_resolver=unavailable)
        assert raised.value.status == status
    else:
        result = check_bundle(zipped(files), b, fb, open_resolver=unavailable)
        assert not result.files_coherent
        assert any(row.name == "Принятый источник OPEN" for row in result.items)
        assert "private operational detail" not in result.model_dump_json()


@pytest.mark.parametrize("member,content", [
    ("release-manifest.json", b'{"local":"C:/Users/' + b'private-name/project"}'),
    ("code/.env", b"LOCAL_CONFIG=private"),
    ("logs/host.log", b"credential=" + b"sk-proj-" + b"x" * 40),
])
def test_release_api_scans_all_members_including_logs_and_final_manifest(member, content):
    files, a, b, fa, fb = package()
    files[member] = content
    result = checked(files, a, b, fa, fb)
    assert not result.files_coherent
    assert any(row.name == "Безопасность комплекта" for row in result.items)
    assert "private-name" not in result.model_dump_json()


def test_receipt_cannot_claim_future_official_publication_or_different_input_bytes():
    files, a, b, fa, fb = package()
    descriptor = ReleaseDescriptor.model_validate_json(files["release-descriptor.json"])
    future = datetime.now(UTC) + timedelta(days=2)
    descriptor.contest_source.scope = "official_closed"
    descriptor.contest_source.receipt = OfficialInputReceipt(published_at=future, received_at=future,
        operator="synthetic-protocol-unit", source_url="https://genesis-exe.com/",
        source_hashes=deepcopy(b["source_hashes"]), operator_confirmed=True)
    files["release-descriptor.json"] = descriptor.model_dump_json().encode()
    for name in list(files):
        if name.startswith("rehearsal_run/"):
            files[name.replace("rehearsal_run/", "closed_run/")] = files.pop(name)
    assert not checked(files, a, b, fa, fb).files_coherent
