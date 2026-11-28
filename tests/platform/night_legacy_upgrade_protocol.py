"""Private actual92 data upgrade protocol; default source, optional --exe final frozen host."""

import argparse
import hashlib
import io
import json
import shutil
import sqlite3
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def post(c, path, body):
    r = c.post("/api/v1" + path, json=body, headers={"Idempotency-Key": f"legacy-upgrade:{time.time_ns()}"})
    assert r.status_code in {200, 202}, (path, r.status_code, r.text)
    return r.json()


def action(c, s, name):
    return post(
        c,
        f"/order-sheets/{s['order_id']}/{name}",
        dict(
            dataset_id=s["dataset_id"],
            expected_version=s["version"],
            operator="automated-upgrade-regression",
            note="Software compatibility regression, not human glass manufacturing",
        ),
    )


@contextmanager
def host(data, exe, port):
    if exe:
        from audit_final_series import Frozen

        server = Frozen(data, port, exe)
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=30) as client:
            try:
                server.start()
                client.get("/api/v1/session").raise_for_status()
                yield client
            finally:
                if server.process is not None:
                    if server.process.poll() is None:
                        try:
                            token = client.get("/api/v1/session").json()["session_token"]
                            client.post(
                                "/api/v1/system/shutdown", headers={"X-GlassFlow-Session": token}
                            ).raise_for_status()
                            server.process.wait(timeout=25)
                        finally:
                            if server.process.poll() is None:
                                server.stop(client)
                            elif server.log is not None:
                                server.log.close()
                    elif server.log is not None:
                        server.log.close()
    else:
        from fastapi.testclient import TestClient

        from glassflow.main import create_app

        with TestClient(create_app(data, testing=True)) as client:
            client.get("/api/v1/session")
            yield client


def queue_reason(c, d, oid):
    r = c.get("/api/v1/workflow/queue", params={"dataset_id": d})
    r.raise_for_status()
    return next(
        x["reason_code"] for x in r.json()["items"] if x["subject_type"] == "order" and x["subject_id"] == oid
    )


def document(c, s, out, name):
    v = post(
        c,
        "/warehouse-documents",
        dict(
            dataset_id=s["dataset_id"],
            subject_type="order",
            subject_id=s["order_id"],
            expected_version=s["version"],
            operator="automated-upgrade-regression",
        ),
    )
    p = c.get(f"/api/v1/warehouse-documents/{v['document_id']}/pdf", params={"dataset_id": s["dataset_id"]})
    p.raise_for_status()
    assert p.content.startswith(b"%PDF")
    reader = PdfReader(io.BytesIO(p.content))
    assert len(reader.pages) >= 1
    text = " ".join(page.extract_text() for page in reader.pages)
    assert "450" in text and "370" in text
    (out / name).write_bytes(p.content)
    return dict(
        document_id=v["document_id"],
        snapshot_hash=v["snapshot_hash"],
        pdf_sha256=hashlib.sha256(p.content).hexdigest(),
        pages=len(reader.pages),
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--old-data", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--exe", type=Path)
    ap.add_argument("--port", type=int, default=8097)
    a = ap.parse_args()
    a.old_data = a.old_data.resolve()
    a.output = a.output.resolve()
    a.exe = a.exe.resolve() if a.exe else None
    assert (
        not a.output.exists()
        and a.old_data != a.output
        and a.old_data not in a.output.parents
        and a.output not in a.old_data.parents
    )
    dbpath = a.old_data / "glassflow.db"
    original_hash = sha(dbpath)
    with sqlite3.connect(f"file:{dbpath.as_posix()}?mode=ro", uri=True) as db:
        values = [
            json.loads(row[0])
            for row in db.execute("SELECT data FROM platform_objects WHERE kind='order_sheet'")
        ]
    s = next(x for x in values if x.get("customer_ref") == "UPGRADE-CUSTOMER")
    assert (
        s["quote_state"] == "confirmed"
        and s["reservation"]["state"] == "active"
        and "unpriced_services" not in s["facts"]["quote"]["processing"]
    )
    d, oid, resid = s["dataset_id"], s["order_id"], s["reservation"]["reservation_id"]
    a.output.mkdir()
    data = a.output / "positive-data"
    shutil.copytree(a.old_data, data)
    report = dict(
        scope="actual stopped92 private database upgrade; automated not human",
        old_data=str(a.old_data),
        old_db_sha256=original_hash,
        source_base="1a0d65f",
        protocol_sha256=sha(Path(__file__)),
        order_source_sha256=sha(ROOT / "backend/glassflow/modules/platform/orders.py"),
        transport="frozen_tcp" if a.exe else "source_production_ASGI",
        old_fact_seal=s["facts_hash"],
        reservation_id=resid,
    )
    if a.exe:
        report.update(
            exe_sha256=sha(a.exe),
            build=json.loads(
                (a.exe.parent / "_internal/glassflow/build-info.json").read_text(encoding="utf8")
            ),
        )
    try:
        with host(data, a.exe, a.port) as c:
            report["warehouse_before_get"] = document(c, s, a.output, "warehouse-before-get.pdf")
            assert queue_reason(c, d, oid) == "WAREHOUSE_CHECK_REQUIRED"
            r = c.get("/api/v1/order-sheets/" + oid, params={"dataset_id": d})
            r.raise_for_status()
            loaded = r.json()
            assert (
                loaded["quote_state"] == "confirmed"
                and loaded["facts_hash"] == s["facts_hash"]
                and loaded["reservation"]["reservation_id"] == resid
            )
            checked = action(c, loaded, "warehouse-check")
            assert checked["warehouse_state"] == "checked" and checked["facts_hash"] == s["facts_hash"]
            report["warehouse_after_save"] = document(c, checked, a.output, "warehouse-after-save.pdf")
            repeated = c.get("/api/v1/order-sheets/" + oid, params={"dataset_id": d}).json()
            assert repeated["quote_state"] == "confirmed" and repeated["warehouse_state"] == "checked"
            assert repeated["facts"]["quote"]["processing"]["unpriced_services"] == []
            assert queue_reason(c, d, oid) == "HANDOVER_REQUIRED"
            report["after_first_save"] = dict(
                version=repeated["version"],
                quote_state=repeated["quote_state"],
                warehouse_state=repeated["warehouse_state"],
                facts_hash=repeated["facts_hash"],
            )
        with host(data, a.exe, a.port) as c:
            restarted = c.get("/api/v1/order-sheets/" + oid, params={"dataset_id": d}).json()
            assert (
                restarted["quote_state"] == "confirmed"
                and restarted["warehouse_state"] == "checked"
                and restarted["facts_hash"] == s["facts_hash"]
            )
            report["warehouse_after_restart"] = document(
                c, restarted, a.output, "warehouse-after-restart.pdf"
            )
            handed = action(c, restarted, "handover")
            assert handed["reservation"]["reservation_id"] == resid
            body = dict(
                dataset_id=d,
                subject_type="order",
                subject_id=oid,
                expected_version=handed["version"],
                execution_ref="upgraded92-automated-execution",
                execution_version=1,
                operator="automated-upgrade-regression",
                note="Automated software regression, not physical manufacturing evidence",
                discrepancy_reason="",
            )
            template = post(c, "/cutting/execution-template", body)
            execution = post(
                c, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")}
            )
            body |= {k: execution[k] for k in ("execution_ref", "execution_version")}
            preview = post(c, "/material-use/preview", body)
            assert preview["actual_area_mm2"] == 450 * 370
            used = post(c, "/material-use", body)
            again = post(c, "/material-use", body)
            assert used["usage_id"] == again["usage_id"]
            summary = c.get("/api/v1/material-use/summary", params={"dataset_id": d}).json()
            assert summary["confirmation_count"] == 1
            piece = c.get("/api/v1/remnants/R006", params={"dataset_id": d}).json()
            assert piece["status"] == "consumed"
            report["handover_u06"] = dict(
                usage_id=used["usage_id"],
                replay_usage_id=again["usage_id"],
                confirmation_count=summary["confirmation_count"],
                reservation_state=used["receipt"]["reservation_state"],
                piece_state=piece["status"],
            )
        negative = a.output / "owner-negative-data"
        shutil.copytree(a.old_data, negative)
        with host(negative, a.exe, a.port) as c:
            q = s["facts"]["quote"]
            changed = post(
                c,
                f"/quotes/{q['quote_id']}/revise",
                dict(
                    dataset_id=d,
                    expected_revision=q["revision"],
                    changes={"customer_id": "OTHER-UPGRADE-CUSTOMER"},
                ),
            )
            stale = c.get("/api/v1/order-sheets/" + oid, params={"dataset_id": d}).json()
            assert stale["quote_state"] == "stale" and stale["stale_code"] == "QUOTE_CUSTOMER_MISMATCH"
            refused = c.post(
                f"/api/v1/order-sheets/{oid}/warehouse-check",
                json=dict(
                    dataset_id=d,
                    expected_version=stale["version"],
                    operator="automated-upgrade-regression",
                    note="Must reject changed quote owner",
                ),
                headers={"Idempotency-Key": "changed-owner-refused"},
            )
            assert refused.status_code == 409
            report["owner_negative"] = dict(
                revision=changed["revision"],
                stale_code=stale["stale_code"],
                warehouse_check_status=refused.status_code,
            )
        assert sha(dbpath) == original_hash
        if a.exe:
            assert sha(a.exe) == report["exe_sha256"]
        report["status"] = "passed"
    except BaseException as e:
        report.update(status="failed", failure=f"{type(e).__name__}: {e}")
        raise
    finally:
        (a.output / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
