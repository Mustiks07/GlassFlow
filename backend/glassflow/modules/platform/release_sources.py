"""Validate the two independent cohorts of a deliverable, without weakening either."""

import csv
import hashlib
import io
import json
from pathlib import PurePosixPath

from glassflow.contracts.release import ReleaseDescriptor, ReleaseSource
from glassflow.modules.platform.exports import SCHEMAS

DESCRIPTOR_NAME = "release-descriptor.json"


def digest(content):
    return hashlib.sha256(content).hexdigest()


def source_prefix(role, source):
    if role == "open":
        return "open_run"
    return "closed_run" if source.scope == "official_closed" else "rehearsal_run"


def descriptor_from_files(files):
    content = files.get(DESCRIPTOR_NAME)
    return ReleaseDescriptor.model_validate_json(content) if content is not None else None


def manifest_for_source(files, source, role, expected):
    prefix = source_prefix(role, source)
    raw = files[f"{prefix}/manifest.json"]
    manifest = json.loads(raw)
    if (digest(raw) != source.manifest_sha256 or manifest != expected
            or manifest.get("run_id") != source.run_id
            or manifest.get("export_id") != source.export_id
            or manifest.get("status") != "ready" or manifest.get("errors")
            or set(manifest.get("files", {})) != set(SCHEMAS)
            or manifest.get("validators", {}).get("cutting_official", {}).get("passed") is not True):
        raise ValueError(f"{role}: accepted manifest identity or validation differs")
    provenance = manifest.get("module_provenance", {})
    if any(p.get("synthetic") for p in provenance.values() if isinstance(p, dict)):
        raise ValueError(f"{role}: synthetic adapters are not accepted results")
    for name, fields in SCHEMAS.items():
        member = "buyers_top50.csv" if role == "contest" and name == "buyers_top50.csv" else f"{prefix}/{name}"
        content = files[member]
        if content.startswith(b"\xef\xbb\xbf") or digest(content) != manifest["files"][name]:
            raise ValueError(f"{role}: CSV bytes differ: {name}")
        reader = csv.DictReader(io.StringIO(content.decode("utf-8"), newline=""), strict=True)
        if reader.fieldnames != fields:
            raise ValueError(f"{role}: CSV schema differs: {name}")
        rows = list(reader)
        if ((name == "picks.csv" and (len(rows) != 25 or len({r["app_id"] for r in rows}) != 25))
                or (name == "sale_cards.csv" and len(rows) != 5)
                or (name == "buyers_top50.csv" and len(rows) != 50)):
            raise ValueError(f"{role}: required CSV cardinality differs: {name}")
    if source.receipt is not None:
        from datetime import UTC, datetime
        # The case's published schedule is a release rule, not an inference from
        # a filename/cardinality. A later organizer change needs a new rule.
        publication_floor = datetime(2026, 11, 29, 5, 0, tzinfo=UTC)  # 10:00 Astana
        if (source.receipt.source_hashes != manifest.get("source_hashes")
                or source.receipt.published_at < publication_floor
                or source.receipt.received_at > datetime.now(UTC)
                or source.receipt.published_at > datetime.now(UTC)):
            raise ValueError("Official input receipt is future-dated or binds different bytes")
    return manifest


def common_runtime(descriptor, open_manifest, contest_manifest=None):
    manifests = [open_manifest] + ([contest_manifest] if contest_manifest is not None else [])
    for manifest in manifests:
        if manifest.get("build_info", {}).get("source_digest") != descriptor.runtime_source_digest:
            raise ValueError("Release sources require this runtime digest")
    selected = contest_manifest if contest_manifest is not None else open_manifest
    if selected.get("buyer_registry_version") != descriptor.buyer_registry_version:
        raise ValueError("The submitted buyer registry belongs to the selected contest source")
    if contest_manifest is not None:
        for kind in ("materials", "kb"):
            if (not open_manifest.get("source_hashes", {}).get(kind)
                    or open_manifest["source_hashes"][kind] != contest_manifest.get("source_hashes", {}).get(kind)):
                raise ValueError("Monthly and contest sources require the same materials and KB")
        if descriptor.contest_source.scope == "official_closed" and all(
            open_manifest.get("source_hashes", {}).get(kind) == contest_manifest.get("source_hashes", {}).get(kind)
            for kind in ("stock", "orders", "questions", "applications", "dialogs")
        ):
            raise ValueError("The OPEN input cohort cannot be relabelled official_closed")


def scoped_summary(facts, role):
    return facts.readme_summary.replace("GLASSFLOW_ACCEPTED_FACTS_", f"GLASSFLOW_{role.upper()}_FACTS_")


def check_scoped_summary(text, facts, role):
    from glassflow.modules.platform.public_facts import check_summary
    prefix = f"GLASSFLOW_{role.upper()}_FACTS_"
    begin, end = f"<!-- {prefix}BEGIN -->", f"<!-- {prefix}END -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise ValueError(f"README requires exactly one checked {role} facts block")
    block = text[text.index(begin):text.index(end) + len(end)].replace(prefix, "GLASSFLOW_ACCEPTED_FACTS_")
    if check_summary(block, facts)[0] != "ready":
        raise ValueError(f"README {role} values or material-value meaning differ")


def make_source(manifest, raw_manifest, scope, receipt=None):
    return ReleaseSource(scope=scope, run_id=manifest["run_id"], export_id=manifest["export_id"],
                         manifest_sha256=digest(raw_manifest), receipt=receipt)


def validate_relative_paths(files):
    """Descriptor paths are fixed by role; reject unsupported namespace aliases."""
    return all(not PurePosixPath(name).is_absolute() and ".." not in PurePosixPath(name).parts
               and "\\" not in name for name in files)
