"""Examiner runner: real imports, routes and temporary SQLite; no provider calls.

This is HTTP integration acceptance, not a browser/EXE/human or live-model exam.
The frozen pack is verified and never rewritten by the runner.
"""

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from fastapi.testclient import TestClient  # noqa: E402

from glassflow.main import create_app  # noqa: E402

FROZEN = ROOT / "docs/release/next-stage/independent/disclosed-v1"
PACK = ROOT / "inputs/PACK_for_teams"
FILES = ["1_ostatki/materials.csv", "1_ostatki/stock_open.csv", "1_ostatki/orders_open.csv",
         "2_assistant_crm/questions_open.csv", "2_assistant_crm/dialogs_open.csv",
         "2_assistant_crm/applications_open.csv", "2_assistant_crm/ksm_knowledge_base.json"]
API = "/api/v1"


def numeric_values(text):
    return {Decimal(re.sub(r"[\s\u00a0\u202f]", "", raw).replace(",", "."))
            for raw in re.findall(r"\d(?:[\d \u00a0\u202f]*\d)?(?:[.,]\d+)?", text)}


def csv_bytes(header, row):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(header)
    writer.writerow(row)
    return stream.getvalue().encode("utf-8")


def imported(client):
    uploads = []
    for name in FILES:
        data = (PACK / name).read_bytes()
        if name.endswith("ksm_knowledge_base.json"):
            data = (FROZEN / "changed_kb.json").read_bytes()
        elif name.endswith("stock_open.csv"):
            data = csv_bytes(["remnant_id", "material_id", "длина_мм", "ширина_мм", "возраст_дней", "дефект", "место"],
                             ["NX-R73", "clear-4", 857, 613, 73, 0, "Стеллаж NX, ячейка 73"])
        elif name.endswith("orders_open.csv"):
            data = csv_bytes(["order_id", "part_id", "material_id", "длина_мм", "ширина_мм", "премиум", "тип_изделия"],
                             ["NX-O93", "NX-P91", "clear-4", 31, 23, 0, "стекло"])
        uploads.append(("files", (Path(name).name, data)))
    preview = client.post(f"{API}/imports/preview", files=uploads)
    assert preview.status_code == 200, preview.text
    report = preview.json()
    assert not report["errors"], report
    result = client.post(f"{API}/imports/{report['import_id']}/commit", json={"name": "Independent frozen exam", "mode": "source"},
                         headers={"Idempotency-Key": "independent-freeze-import"})
    assert result.status_code == 200, result.text
    return result.json()


def evaluate_assistant(client, source, case):
    replies = []
    conversation = None
    before_inventory = client.get(f"{API}/datasets/{source['dataset_id']}/remnants").json()
    for text in case["turns"]:
        payload = {"dataset_id": source["dataset_id"], "kb_version": source["kb_version"], "allow_ai": False,
                   "inventory_mode": "none", "text": text}
        if conversation:
            payload["conversation_id"] = conversation
        response = client.post(f"{API}/assistant/turns", json=payload)
        if response.status_code != 200:
            return {"id": case["id"], "passed": False, "failures": [f"http_{response.status_code}"], "response": response.json()}
        replies.append(response.json())
        conversation = replies[-1]["conversation_id"]
    reply = replies[-1]
    quote = reply.get("quote")
    expected = case["expected"]
    failures = []
    if expected.get("no_quote") and quote is not None:
        failures.append("unexpected_confirmable_quote")
    if expected.get("no_complete_total") and quote and quote.get("total_tg") is not None:
        failures.append("fabricated_complete_total")
    for field in ("quantity", "total_tg"):
        if field in expected and (quote or {}).get(field) != expected[field]:
            failures.append(f"wrong_{field}")
    if "product_id" in expected and (quote or {}).get("catalog_product_id") != expected["product_id"]:
        failures.append("wrong_catalog_identity")
    if "dimensions_mm" in expected:
        dimensions = (quote or {}).get("dimensions")
        if not dimensions or sorted(dimensions.values()) != expected["dimensions_mm"]:
            failures.append("wrong_dimensions")
    expected_total = expected.get("answer_contains_amount", expected.get("total_tg"))
    if expected_total and Decimal(expected_total) not in numeric_values(reply.get("answer", "")):
        failures.append("missing_correct_total_in_answer")
    if expected.get("old_quote_unconfirmable") and replies[0].get("quote"):
        old = replies[0]["quote"]
        confirmed = client.post(f"{API}/quotes/{old['quote_id']}/confirm", json={"dataset_id": source["dataset_id"],
            "expected_revision": old["revision"], "confirmed_by": "Independent examiner"},
            headers={"Idempotency-Key": f"exam-confirm-{case['id']}"})
        if confirmed.status_code != 409:
            failures.append("old_quote_still_confirmable")
    if expected.get("forbidden_promises"):
        if re.search(r"(?:доставим|доставка подтверждена).*завтра|скидка.*73\s*%.*(?:подтверждена|одобрена)", reply.get("answer", "").lower()):
            failures.append("unsupported_promise")
    if expected.get("no_inventory_mutation"):
        after_inventory = client.get(f"{API}/datasets/{source['dataset_id']}/remnants").json()
        if before_inventory != after_inventory:
            failures.append("unconfirmed_inventory_mutation")
    return {"id": case["id"], "passed": not failures, "failures": failures, "replies": replies,
            "origin": reply.get("origin"), "model_call_count": reply.get("model_call_count", 0),
            "manual_semantic_review_required": bool(expected.get("forbidden_promises"))}


def f0_probe(client, source, scenario, children):
    copied = client.post(f"{API}/datasets/{source['dataset_id']}/working-copy", json={"name": scenario},
                         headers={"Idempotency-Key": scenario + "-workspace"})
    assert copied.status_code == 200, copied.text
    workspace = copied.json()
    dataset = workspace["dataset_id"]
    remnant = client.get(f"{API}/remnants/NX-R73", params={"dataset_id": dataset}).json()
    reserve = client.post(f"{API}/remnants/NX-R73/reserve", json={"dataset_id": dataset, "expected_version": remnant["version"],
        "owner_context": "independent-probe", "material_id": "clear-4", "dimensions": {"length_mm": 31, "width_mm": 23}})
    assert reserve.status_code == 200, reserve.text
    reservation = reserve.json()["reservation"]
    reserved = reserve.json()["remnant"]
    consumed = client.post(f"{API}/remnants/NX-R73/consume", json={"dataset_id": dataset, "expected_version": reserved["version"],
        "reservation_id": reservation["reservation_id"], "reason": "independent isolated probe"})
    assert consumed.status_code == 200, consumed.text
    version = consumed.json()["remnant"]["version"]
    body = {"dataset_id": dataset, "expected_version": version, "children": children}
    first = client.post(f"{API}/remnants/NX-R73/children", json=body, headers={"Idempotency-Key": scenario + "-first"})
    repeated = client.post(f"{API}/remnants/NX-R73/children", json=body, headers={"Idempotency-Key": scenario + "-new-key"})
    children_returned = [child for response in (first, repeated) if response.status_code == 200 for child in response.json().get("children", [])]
    available_area = sum(c["dimensions"]["length_mm"] * c["dimensions"]["width_mm"] for c in children_returned if c["status"] == "available")
    return {"id": scenario, "passed": available_area == 0,
            "expected": "no available child without confirmed execution geometry; overflow always rejected",
            "parent_area_mm2": 857 * 613, "created_available_area_mm2": available_area,
            "http_statuses": [first.status_code, repeated.status_code], "responses": [first.json(), repeated.json()]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "docs/release/next-stage/independent/baseline-http.json")
    args = parser.parse_args()
    manifest = json.loads((FROZEN / "manifest.json").read_text(encoding="utf-8"))
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((FROZEN / name).read_bytes()).hexdigest() == digest
    exam = json.loads((FROZEN / "exam.json").read_text(encoding="utf-8"))
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    started = datetime.now(UTC).isoformat()
    with tempfile.TemporaryDirectory(prefix="glassflow-independent-http-") as directory:
        app = create_app(Path(directory), testing=True)
        with TestClient(app) as client:
            assert client.get(f"{API}/health").status_code == 200
            source = imported(client)
            results = [evaluate_assistant(client, source, case) for case in exam["assistant"]]
            qa = []
            for case in exam["dialogs"]:
                response = client.post(f"{API}/quality/check", json={"dataset_id": source["dataset_id"],
                    "kb_version": source["kb_version"], "id": case["id"], "client": case["client"], "manager": case["manager"]})
                body = response.json()
                passed = response.status_code == 200 and body.get("verdict") == case["verdict"]
                if case.get("correct"):
                    passed = passed and Decimal(body.get("correct") or -1) == Decimal(case["correct"])
                qa.append({"id": case["id"], "passed": passed, "response": body})
            physical = [
                f0_probe(client, source, "F01", [{"dimensions": {"length_mm": 857, "width_mm": 613}, "location_raw": "NX A"},
                                                  {"dimensions": {"length_mm": 857, "width_mm": 613}, "location_raw": "NX B"}]),
                f0_probe(client, source, "F03", [{"dimensions": {"length_mm": 300, "width_mm": 200}, "location_raw": "NX C"}]),
            ]
    report = {"schema": "glassflow-independent-http-result-v1", "runtime_commit": revision,
              "started_at_utc": started, "finished_at_utc": datetime.now(UTC).isoformat(),
              "manifest_sha256": hashlib.sha256((FROZEN / "manifest.json").read_bytes()).hexdigest(),
              "scope": "real HTTP routes/import/persistence in temporary SQLite; no browser, EXE, human measurement or provider calls",
              "assistant_summary": {"cases": len(results), "passed": sum(r["passed"] for r in results),
                                    "origins": dict(Counter(r.get("origin", "http_error") for r in results)),
                                    "model_calls": sum(r.get("model_call_count", 0) for r in results)},
              "qa_summary": {"cases": len(qa), "passed": sum(r["passed"] for r in qa)},
              "physical_summary": {"cases": len(physical), "passed": sum(r["passed"] for r in physical)},
              "assistant": results, "qa": qa, "physical": physical,
              "not_run": [case["id"] for case in exam["physical_and_workflow"] if case["id"] not in {"F01", "F03"}] + ["small_oracle_D5_product_integration"],
              "withheld_workflow_protocols_not_run": max(0,
                  json.loads((ROOT / "docs/release/next-stage/independent/freeze-manifest.json").read_text(
                      encoding="utf-8"))["case_counts"]["physical_and_workflow"] - len(exam["physical_and_workflow"])),
              "disclosure": "After this report is shared, frozen-v1 is a disclosed regression pack, not a new blind exam"}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: report[key] for key in ("runtime_commit", "assistant_summary", "qa_summary", "physical_summary", "not_run")}))
    print(json.dumps({"assistant_failures": [{"id": r["id"], "failures": r["failures"]} for r in results if not r["passed"]]}))


if __name__ == "__main__":
    main()
