"""Recompute public figures from pinned solution bytes and verified input bytes."""

import csv
import hashlib
import io
from pathlib import Path

from sqlalchemy import select

from glassflow.contracts.cutting import Placement
from glassflow.contracts.public_facts import PublicRunFacts
from glassflow.core.errors import AppError
from glassflow.core.models import SourceRow
from glassflow.core.snapshots import cutting_snapshot
from glassflow.core.uow import canonical_hash
from glassflow.modules.cutting.conversion import snapshot_from_input, to_assignment
from glassflow.modules.cutting.geometry import validate_plan
from glassflow.modules.cutting.metrics import compute_metrics
from glassflow.modules.insights.passports import passport
from glassflow.modules.platform.runs import find_run

BEGIN = "<!-- GLASSFLOW_ACCEPTED_FACTS_BEGIN -->"
END = "<!-- GLASSFLOW_ACCEPTED_FACTS_END -->"


def actual_solver(manifest):
    """Canonical accepted-plan provenance outranks historical requested settings."""
    config = manifest.get("module_provenance", {}).get("cutting", {}).get("config")
    return config if isinstance(config, dict) else manifest.get("solver", {})


def summary(run_id, metrics):
    m = metrics
    return (f"{BEGIN}\n"
        f"Проверенный прогон `{run_id}`: покрытие {m.coverage_percent.replace('.', ',')}%; "
        f"{m.covered_parts}/{m.total_parts} деталей; {m.fully_covered_orders}/{m.total_orders} целых заказов; "
        f"свободных исходных кусков {m.free_original_remnants}.\n\n"
        f"Оценка замещения материала: {m.replacement_value_tg.replace('.', ',')} тенге. "
        "Это оценка материала, не прибыль и не подтверждённые продажи. "
        "Результат конкретного снимка не подтверждает прохождение официального закрытого прогона.\n"
        f"{END}")


def from_files(manifest, sources, solution):
    if manifest.get("status") != "ready" or manifest.get("validators", {}).get("cutting_official", {}).get("passed") is not True:
        raise ValueError("A complete accepted run with official geometry validation is required")
    parsed = {}
    for kind in ("materials", "orders", "stock"):
        content = sources[kind]
        if hashlib.sha256(content).hexdigest() != manifest["source_hashes"][kind]:
            raise ValueError("Source bytes do not match accepted input hashes")
        parsed[kind] = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline="")))
    for row in parsed["stock"]:
        if row["возраст_дней"] == "":
            row["возраст_дней"] = None
    if hashlib.sha256(solution).hexdigest() != manifest["files"]["solution.csv"]:
        raise ValueError("Solution differs from accepted bytes")
    snapshot = snapshot_from_input(cutting_snapshot(manifest["dataset_id"], parsed, {}))
    rows = list(csv.DictReader(io.StringIO(solution.decode("utf-8"), newline="")))
    if not rows or set(rows[0]) != {"part_id", "remnant_id", "x_mm", "y_mm", "rot"}:
        raise ValueError("Exact solution columns required")
    assignments = [to_assignment(Placement(part_id=r["part_id"], remnant_id=r["remnant_id"],
        x_mm=int(r["x_mm"]) if r["x_mm"] else None, y_mm=int(r["y_mm"]) if r["y_mm"] else None,
        rot=int(r["rot"]) if r["rot"] else None)) for r in rows]
    report = validate_plan(snapshot, assignments)
    if not report.valid:
        raise ValueError("Independent source geometry validation failed")
    metrics, _ = compute_metrics(snapshot, report)
    identity = dict(run_id=manifest["run_id"], dataset_id=manifest["dataset_id"], input_hash=manifest["input_hash"],
        source_hashes=manifest["source_hashes"], result_refs=manifest["result_refs"], solver_config=actual_solver(manifest),
        cutting=metrics.model_dump(mode="json"))
    return PublicRunFacts(**identity, facts_hash=canonical_hash(identity), readme_summary=summary(manifest["run_id"], metrics))


def accepted(session, data_dir, run_id):
    run = find_run(session, run_id)
    value = passport(session, data_dir, run_id, run.dataset_id, "accepted")
    return from_passport(session, data_dir, value)


def from_passport(session, data_dir, value):
    """Recompute facts for one already captured, verified accepted cohort."""
    inputs = {}
    for kind in ("materials", "orders", "stock"):
        source = session.scalar(select(SourceRow).where(SourceRow.dataset_id == value.dataset_id, SourceRow.kind == kind))
        if source is None:
            raise AppError(409, "PUBLIC_FACTS_SOURCE_MISSING", "Нет исходных байтов для проверки публичных чисел.")
        inputs[kind] = source.content
    directory = Path(data_dir) / "exports" / value.run_id / value.export_id
    try:
        return from_files(value.manifest, inputs, (directory / "solution.csv").read_bytes())
    except (ValueError, KeyError, OSError):
        raise AppError(409, "PUBLIC_FACTS_INVALID", "Публичные числа не прошли проверку по входам и принятому CSV.") from None


def check_summary(text, facts):
    """Check values AND meaning; unchanged CSV hashes cannot excuse claiming profit."""
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        return "needs_review", "Добавьте проверенный блок чисел выбранного прогона в README."
    start, end = text.index(BEGIN), text.index(END) + len(END)
    actual = text[start:end].replace("\r\n", "\n")
    if " ".join(actual.split()) != " ".join(facts.readme_summary.split()):
        return "mismatch", "Числа, версия или смысл оценки материала отличаются от принятого прогона."
    return "ready", "Публичный блок сверён по исходным CSV, геометрии, числам и смыслу оценки."


def verify_identity(data, manifest):
    """Check an exported copy against the accepted cohort and its canonical rendering."""
    value = PublicRunFacts.model_validate(data.model_dump(mode="json") if hasattr(data, "model_dump") else data)
    identity = value.model_dump(include={"run_id", "dataset_id", "input_hash", "source_hashes", "result_refs",
                                         "solver_config", "cutting"}, mode="json")
    if (any(getattr(value, k) != manifest.get(k) for k in (
            "run_id", "dataset_id", "input_hash", "source_hashes", "result_refs"))
            or value.solver_config != actual_solver(manifest)
            or value.facts_hash != canonical_hash(identity)
            or value.readme_summary != summary(value.run_id, value.cutting)):
        raise ValueError("Public facts do not match the accepted cohort or their checked rendering")
    return value
