"""Real final-EXE isolation and concurrent plan.commit protocol. No DB access or fixtures."""

import argparse
import csv
import hashlib
import io
import json
import socket
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import httpx
from audit_final_series import Frozen
from post_acceptance import INPUTS, PACK, ROOT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class HTTP:
    def __init__(self, port, directory):
        self.url = f"http://127.0.0.1:{port}"
        self.directory = directory
        self.client = httpx.Client(base_url=self.url, trust_env=False, timeout=90)
        self.token = self.client.get("/api/v1/session").json()["session_token"]
        self.client.headers["X-GlassFlow-Session"] = self.token
        self.trace = []

    def call(self, method, path, body=None, *, expected=(200, 202), key=None, **kwargs):
        request = self.client.build_request(
            method,
            "/api/v1" + path,
            json=body,
            headers={"Idempotency-Key": key or f"native-extra:{time.time_ns()}"},
            **kwargs,
        )
        request_bytes = request.read()
        response = self.client.send(request)
        self.trace.append(
            {
                "method": method,
                "path": path,
                "status": response.status_code,
                "request_sha256": sha(request_bytes),
                "response_sha256": sha(response.content),
            }
        )
        save(self.directory / "http-fingerprints.json", self.trace)
        assert response.status_code in expected, (path, response.status_code, response.text[:2000])
        return response.json()

    def get(self, path, **kwargs):
        return self.call("GET", path, **kwargs)

    def post(self, path, body=None, **kwargs):
        return self.call("POST", path, body, **kwargs)


@contextmanager
def native(args, name, port, report):
    directory = args.output / name
    directory.mkdir()
    host = Frozen(directory / "data", port, args.exe)
    http = None
    try:
        host.start()
        http = HTTP(port, directory)
        report["pid"] = host.process.pid
        ready = http.get("/ready")
        save(directory / "ready.json", ready)
        html = http.client.get("/")
        html.raise_for_status()
        report["served_html_sha256"] = sha(html.content)
        yield http, directory
    finally:
        if host.process is not None:
            if host.process.poll() is None:
                with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=15) as owner:
                    token = owner.get("/api/v1/session").json()["session_token"]
                    response = owner.post("/api/v1/system/shutdown", headers={"X-GlassFlow-Session": token})
                    report["shutdown_http"] = response.status_code
                    response.raise_for_status()
                host.process.wait(timeout=30)
            report["exit_code"] = host.process.returncode
        if host.log:
            host.log.close()
        if http:
            http.client.close()
        with socket.socket() as probe:
            report["port_closed"] = probe.connect_ex(("127.0.0.1", port)) != 0
        save(directory / "host-result.json", report)
        assert report.get("exit_code") == 0 and report["port_closed"], report


def original_files():
    return {Path(relative).name: (PACK / relative).read_bytes() for relative in INPUTS}


def import_files(http, directory, files, name):
    for filename, raw in files.items():
        (directory / filename).parent.mkdir(parents=True, exist_ok=True)
        (directory / filename).write_bytes(raw)
    preview = http.post("/imports/preview", files=[("files", (name, raw)) for name, raw in files.items()])
    save(directory / "preview.json", preview)
    assert not preview["errors"], preview
    source = http.post(f"/imports/{preview['import_id']}/commit", {"name": name, "mode": "source"})
    assert source["mode"] == "source"
    return source


def snapshot(http, dataset_id):
    dataset = http.get(f"/datasets/{dataset_id}")
    metrics = http.get("/analytics/managers", params={"dataset_id": dataset_id})
    assert {"M1", "M2", "M3", "M4", "M5"} <= {row["manager"] for row in metrics}
    remnants = http.get("/remnants", params={"dataset_id": dataset_id, "limit": 200})
    assert len(remnants) == len({row["remnant_id"] for row in remnants}) == 200
    return {
        "dataset": dataset,
        "source_manifests": {
            kind: http.get(f"/datasets/{dataset_id}/sources/{kind}") for kind in dataset["source_hashes"]
        },
        "catalog": http.get("/catalog", params={"dataset_id": dataset_id}),
        "kb_head": http.get(f"/datasets/{dataset_id}/kb"),
        "M1_M5": metrics,
        "remnants": remnants,
        "labor_studies": http.get("/labor-studies", params={"dataset_id": dataset_id}),
        "projections": http.get("/economics/projections", params={"dataset_id": dataset_id}),
    }


def quote(http, dataset_id):
    versions = http.get("/catalog/versions", params={"dataset_id": dataset_id})
    version = next(row["kb_version"] for row in versions if row["current"])
    value = http.post(
        "/quotes",
        {
            "dataset_id": dataset_id,
            "kb_version": version,
            "catalog_product_id": "steklo-6-prozrachnoe",
            "quantity": 1,
            "dimensions": {"length_mm": 450, "width_mm": 370},
            "processing": {"kind": "euro_edge", "sides": "all"},
            "inventory_mode": "free_whole_remnants",
        },
    )
    assert value["total_tg"] is not None, value
    return {
        field: value.get(field)
        for field in (
            "product_name",
            "quantity",
            "dimensions",
            "processing",
            "total_tg",
            "known_subtotal_tg",
            "material_id",
            "kb_version",
            "components",
        )
    }


def run(http, dataset_id, buyer_version, args, directory):
    task = http.post(
        "/runs",
        {
            "dataset_id": dataset_id,
            "config_version": "native-final-isolation-v1",
            "buyer_registry_version": buyer_version,
            "ai_profile": "local_limited",
            "solver_config": {
                "profile": "quick",
                "time_limit_seconds": args.seconds,
                "workers": 1,
                "minimum_free_remnants": 5,
            },
            "total_budget_seconds": args.budget,
            "export_reserve_seconds": 10,
        },
    )
    end = time.monotonic() + args.budget + 60
    while True:
        view = http.get("/runs/" + task["run_id"])
        if view["status"] != "running":
            break
        assert time.monotonic() < end, "Run observer timeout"
        time.sleep(0.5)
    save(directory / "run.json", view)
    assert view["status"] == "completed" and not view["missing_modules"], view
    delivery = http.get(f"/runs/{task['run_id']}/accepted-result")
    for name, url in delivery["files"].items():
        response = http.client.get(url)
        response.raise_for_status()
        (directory / name).write_bytes(response.content)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "ready"
    expected = http.get(f"/datasets/{dataset_id}")["source_hashes"]
    assert manifest["source_hashes"] == expected
    hashes = {name: sha((directory / name).read_bytes()) for name in delivery["files"]}
    for name, expected_hash in manifest["files"].items():
        assert hashes[name] == expected_hash
    metrics = http.get("/analytics/managers", params={"dataset_id": manifest["dataset_id"]})
    save(directory / "delivery.json", delivery)
    save(directory / "M1-M5.json", metrics)
    return {
        "run_id": task["run_id"],
        "delivery": delivery,
        "download_sha256": hashes,
        "manifest": manifest,
        "M1_M5": metrics,
    }


def exercise_workspace_labor(http, workspace_id, file_sha, quote_facts):
    operator = "native-developer-automation"
    study = http.post(
        "/labor-studies",
        {
            "dataset_id": workspace_id,
            "name": "Automated timer isolation check",
            "protocol": "Start and finish the actual application timer through the local API.",
            "observer": operator,
            "start_definition": "Request timer start before a repeat quote.",
            "end_definition": "Stop timer after receipt of the repeat quote.",
        },
    )
    path = f"/labor-studies/{study['study_id']}/measurements"
    started = http.post(
        path,
        {
            "dataset_id": workspace_id,
            "expected_version": study["version"],
            "pair_id": "native-quote",
            "task_id": "native-repeat-quote",
            "task_input_ref": "working-copy-kb",
            "input_hash": file_sha,
            "operator": operator,
            "method": "app",
            "planned_order": "app_first",
        },
    )
    assert started["measurements"][0]["state"] == "running"
    assert quote(http, workspace_id) == quote_facts
    measurement_id = started["measurements"][0]["measurement_id"]
    finished = http.post(
        f"{path}/{measurement_id}/finish",
        {
            "dataset_id": workspace_id,
            "expected_version": started["version"],
            "operator": operator,
            "result_ref": f"quote-facts-sha256:{sha(json.dumps(quote_facts, sort_keys=True).encode())}",
        },
    )
    observed = finished["measurements"][0]
    assert finished["version"] == started["version"] + 1
    assert observed["state"] == "finished" and float(observed["recorded_running_seconds"]) > 0
    assert observed["human_confirmed"] is False and observed["attested_active_seconds"] is None
    assert finished["ready_pair_count"] == 0 and finished["export_ready"] is False
    return finished


def exercise_workspace_projections(http, workspace_id, original_runs, directory):
    choices = http.get("/economics/scenarios/sources", params={"dataset_id": workspace_id})["results"]
    selected = {item["run_id"]: item for item in choices if item["run_id"] in original_runs}
    selected = [selected[run_id] for run_id in original_runs]
    assert selected[0]["comparison_key"] == selected[1]["comparison_key"], selected
    assert selected[0]["reference"] != selected[1]["reference"]
    assumptions = {
        "monthly_dataset_multiplier": "1",
        "monthly_operations": "100",
        "hourly_rate_tg": "3600",
        "hourly_rate_basis": "Developer scenario assumption",
        "monthly_volume_basis": "Developer scenario assumption for 100 operations",
        "ai_monthly_tg": "0",
        "ai_cost_basis": "Local execution",
        "hosting_monthly_tg": "0",
        "support_monthly_tg": "100",
        "implementation_tg": "1000",
        "implementation_basis": "Developer scenario assumption",
        "material_use_fraction": "1",
        "material_use_basis": "Developer scenario assumption for the material delta",
    }
    body = {
        "dataset_id": workspace_id,
        "name": "Developer forecast isolation check",
        "baseline_ref": selected[0]["reference"],
        "final_ref": selected[1]["reference"],
        "assumptions": assumptions,
    }
    before = http.post("/economics/projections", body)
    after = http.post(
        "/economics/projections",
        body | {"assumptions": assumptions | {"support_monthly_tg": "200"}},
    )
    assert before["projection_id"] != after["projection_id"]
    assert before["result_hash"] != after["result_hash"]
    for projection in (before, after):
        assert projection["evidence_mode"] == "explicit_assumptions"
        assert projection["results"]["labor_status"] == "not_included"
        assert projection["results"]["confirmed_cash_savings_tg"] is None
    save(directory / "workspace-forecasts.json", {"before": before, "after": after, "sources": selected})
    return [before["projection_id"], after["projection_id"]]


def isolation(args, result):
    with native(args, "isolation", args.port, result) as (http, directory):
        files = original_files()
        source = import_files(http, directory / "inputs", files, "Original immutable native isolation source")
        d = source["dataset_id"]
        kinds = {
            "stock": "stock_open.csv",
            "orders": "orders_open.csv",
            "materials": "materials.csv",
            "kb": "ksm_knowledge_base.json",
            "questions": "questions_open.csv",
            "dialogs": "dialogs_open.csv",
            "applications": "applications_open.csv",
        }
        assert source["source_hashes"] == {kind: sha(files[name]) for kind, name in kinds.items()}
        buyer = http.post(
            "/buyers/import",
            params={"dataset_id": d},
            files={
                "file": ("buyers.platform.csv", (ROOT / "data/buyers/buyers.platform.csv").read_bytes()),
                "evidence": (
                    "evidence.platform.json",
                    (ROOT / "data/buyers/evidence.platform.json").read_bytes(),
                ),
            },
        )
        assert buyer["status"] == "verified" and buyer["count"] == 50, buyer
        before = snapshot(http, d)
        price_before = quote(http, d)
        first_dir = directory / "run-before"
        first_dir.mkdir()
        first = run(http, d, buyer["version"], args, first_dir)
        save(directory / "before.json", {"snapshot": before, "quote": price_before, "run": first})
        workspace = http.post(f"/datasets/{d}/working-copy", {"name": "Mutated separate working copy"})
        w = workspace["dataset_id"]
        current = http.get(f"/datasets/{w}/kb")
        kb = json.loads(files["ksm_knowledge_base.json"])
        product = next(row for row in kb["товары"] if row["id"] == "steklo-6-prozrachnoe")
        old_price = product["цена_за_м2_тг"]
        product["цена_за_м2_тг"] = 9100
        changed_kb = json.dumps(kb, ensure_ascii=False).encode("utf-8")
        changed = http.post(
            f"/datasets/{w}/kb",
            data={"expected_version": str(current["version"])},
            files={"file": ("workspace-price.json", changed_kb, "application/json")},
        )
        assert changed["sha256"] == sha(changed_kb) and str(old_price) != "9100"
        workspace_quote = quote(http, w)
        assert workspace_quote["total_tg"] != price_before["total_tg"]
        study = exercise_workspace_labor(http, w, changed["sha256"], workspace_quote)
        save(directory / "workspace-labor-timer.json", study)
        piece = http.get("/remnants/R006", params={"dataset_id": w})
        reserved = http.post(
            "/remnants/R006/reserve",
            {
                "dataset_id": w,
                "expected_version": piece["version"],
                "owner_context": "native-isolation-owner",
                "material_id": piece["material_id"],
                "dimensions": {"length_mm": 450, "width_mm": 370},
            },
        )
        reserved_piece = reserved["remnant"]
        resized = dict(reserved_piece["dimensions"])
        resized["length_mm"] -= 7
        measurement = http.call(
            "PATCH",
            "/remnants/R006/measurement",
            {
                "dataset_id": w,
                "expected_version": reserved_piece["version"],
                "previous_dimensions": reserved_piece["dimensions"],
                "dimensions": resized,
                "reason": "Developer isolation scenario: changed working-copy dimensions",
            },
        )
        after_piece = http.get("/remnants/R006", params={"dataset_id": w})
        assert after_piece["dimensions"] == resized and after_piece["version"] > reserved_piece["version"]
        assert after_piece["active_reservation_id"] == reserved["reservation"]["reservation_id"]
        second_dir = directory / "run-after"
        second_dir.mkdir()
        second = run(http, d, buyer["version"], args, second_dir)
        assert first["run_id"] != second["run_id"]
        assert first["M1_M5"] == second["M1_M5"] == before["M1_M5"]
        after = snapshot(http, d)
        price_after = quote(http, d)
        save(
            directory / "after.json",
            {
                "snapshot": after,
                "quote": price_after,
                "run": second,
                "workspace": workspace,
                "changed_kb": changed,
                "reserved": reserved,
                "measurement": measurement,
                "changed_piece": after_piece,
            },
        )
        assert after == before, "Original source/catalog/KB/manager metrics/inventory changed"
        assert price_after == price_before, "Original quote facts changed"
        reopened = http.get(f"/runs/{first['run_id']}/accepted-result")
        assert reopened == first["delivery"], "Original pinned delivery reference changed"
        for name, url in reopened["files"].items():
            response = http.client.get(url)
            response.raise_for_status()
            assert sha(response.content) == first["download_sha256"][name], name
        for name, raw in files.items():
            assert (directory / "inputs" / name).read_bytes() == raw
        result.update(
            source_snapshot_and_history_verified=True,
            original_inventory_count=200,
            workspace_labor_timer_finished_and_unattested=True,
        )
        projections = exercise_workspace_projections(http, w, [first["run_id"], second["run_id"]], directory)
        after_forecasts = snapshot(http, d)
        assert after_forecasts == before
        assert http.get("/analytics/managers", params={"dataset_id": w}) == before["M1_M5"]
        assert http.get(f"/runs/{first['run_id']}/accepted-result") == first["delivery"]
        save(directory / "source-snapshot-after-forecasts.json", after_forecasts)
        result.update(
            status="PASS",
            workspace_forecast_versions_with_different_results=projections,
            source_dataset_id=d,
            workspace_dataset_id=w,
            first_run_id=first["run_id"],
            repeated_run_id=second["run_id"],
            original_snapshots_equal=True,
            original_prices_equal=True,
            M1_M5_equal=True,
            pinned_first_run_bytes_unchanged=True,
        )


def tiny_files():
    files = original_files()
    overrides = {
        "stock_open.csv": [
            {
                "remnant_id": "NATIVE-RACE-R001",
                "material_id": "clear-6",
                "длина_мм": "600",
                "ширина_мм": "400",
                "возраст_дней": "1",
                "дефект": "0",
                "место": "Учебный стенд конкурентного подтверждения",
            }
        ],
        "orders_open.csv": [
            {
                "order_id": "NATIVE-RACE-O001",
                "part_id": f"NATIVE-RACE-P00{i}",
                "material_id": "clear-6",
                "длина_мм": "200",
                "ширина_мм": "100",
                "премиум": "0",
                "тип_изделия": "учебная полка",
            }
            for i in (1, 2)
        ],
    }
    for name, rows in overrides.items():
        columns = next(csv.reader(io.StringIO(files[name].decode("utf-8-sig"))))
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=columns, lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(rows)
        files[name] = output.getvalue().encode("utf-8")
    return files


def solve(http, dataset_id):
    job = http.post(
        "/cutting/solve",
        {
            "dataset_id": dataset_id,
            "config": {"profile": "quick", "time_limit_seconds": 1, "workers": 1, "minimum_free_remnants": 0},
        },
    )
    end = time.monotonic() + 45
    while job["state"] in {"queued", "running"}:
        assert time.monotonic() < end
        time.sleep(0.2)
        job = http.get("/jobs/" + job["job_id"])
    assert job["state"] == "completed", job
    plan = job["result"]
    assert plan["status"] == "validated"
    assert {row["remnant_id"] for row in plan["placements"]} == {"NATIVE-RACE-R001"}
    return plan


def concurrency(args, result):
    with native(args, "plan-commit-race", args.race_port, result) as (http, directory):
        source = import_files(
            http, directory / "inputs", tiny_files(), "Developer one-piece plan.commit input"
        )
        workspace = http.post(
            f"/datasets/{source['dataset_id']}/working-copy", {"name": "Concurrent same-owner plan.commit"}
        )
        d = workspace["dataset_id"]
        plans = [solve(http, d), solve(http, d)]
        assert plans[0]["plan_id"] != plans[1]["plan_id"]
        piece = http.get("/remnants/NATIVE-RACE-R001", params={"dataset_id": d})
        assert piece["status"] == "available" and piece["active_reservation_id"] is None
        bodies = [
            {
                "dataset_id": d,
                "plan_revision": plan["revision"],
                "expected_remnant_versions": {"NATIVE-RACE-R001": piece["version"]},
                "owner_context": "same-native-owner",
            }
            for plan in plans
        ]
        before_events = http.get("/cutting/events", params={"dataset_id": d, "limit": 1000})
        barrier = threading.Barrier(2)

        def commit(index):
            path = f"/api/v1/plans/{plans[index]['plan_id']}/commit"
            key = f"native-race-plan-commit-{index}"
            with httpx.Client(base_url=http.url, trust_env=False, timeout=60) as independent:
                barrier.wait(timeout=10)
                started = time.monotonic_ns()
                response = independent.post(
                    path,
                    json=bodies[index],
                    headers={"X-GlassFlow-Session": http.token, "Idempotency-Key": key},
                )
                finished = time.monotonic_ns()
            return {
                "index": index,
                "path": path,
                "key": key,
                "body": bodies[index],
                "status": response.status_code,
                "response": response.json(),
                "started_monotonic_ns": started,
                "finished_monotonic_ns": finished,
            }

        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(commit, index) for index in range(2)]
            results = [future.result(timeout=75) for future in pending]
        save(directory / "concurrent-responses.json", results)
        assert max(row["started_monotonic_ns"] for row in results) < min(
            row["finished_monotonic_ns"] for row in results
        ), "Client HTTP intervals did not overlap"
        assert sorted(row["status"] for row in results) == [200, 409], results
        winner = next(row for row in results if row["status"] == 200)
        loser = next(row for row in results if row["status"] == 409)
        assert loser["response"]["code"] in {
            "VERSION_CONFLICT",
            "CONCURRENT_UPDATE",
            "DOUBLE_RESERVATION",
            "CONCURRENT_COMMIT",
            "REMNANT_RESERVED",
            "PLAN_INVALID",
        }
        assert len(winner["response"]["reservations"]) == 1
        reservation = winner["response"]["reservations"][0]
        assert reservation["owner_context"] == "same-native-owner"
        current = http.get("/remnants/NATIVE-RACE-R001", params={"dataset_id": d})
        assert current["status"] == "reserved" and current["version"] == piece["version"] + 1
        assert current["active_reservation_id"] == reservation["reservation_id"]
        events = http.get("/cutting/events", params={"dataset_id": d, "limit": 1000})
        added = [
            row for row in events if row["event_id"] not in {event["event_id"] for event in before_events}
        ]
        assert len([row for row in added if row["action"] == "remnant.reserved"]) == 1, added
        assert len([row for row in added if row["action"] == "plan.committed"]) == 1, added
        statuses = http.get("/plans", params={"dataset_id": d})
        assert len([row for row in statuses if row["status"] == "committed"]) == 1
        path = winner["path"].removeprefix("/api/v1")
        replay = http.post(path, winner["body"], key=winner["key"])
        assert replay == winner["response"], "Same idempotency key/body changed result"
        changed = http.post(
            path, winner["body"] | {"owner_context": "changed-owner"}, key=winner["key"], expected=(409,)
        )
        assert changed["code"] == "IDEMPOTENCY_KEY_REUSED", changed
        unkeyed_repeat = http.post(path, winner["body"], key="different-key-after-commit", expected=(409,))
        assert unkeyed_repeat["code"] == "PLAN_ALREADY_COMMITTED", unkeyed_repeat
        assert http.get("/cutting/events", params={"dataset_id": d, "limit": 1000}) == events
        assert http.get("/remnants/NATIVE-RACE-R001", params={"dataset_id": d}) == current
        assert http.get("/plans", params={"dataset_id": d}) == statuses
        save(
            directory / "side-effects.json",
            {
                "before": before_events,
                "after": events,
                "current_remnant": current,
                "plans": statuses,
                "replay": replay,
                "changed_body": changed,
            },
        )
        result.update(
            status="PASS",
            dataset_id=d,
            simultaneous_client_intervals=True,
            same_owner_and_version=True,
            winner_plan_id=plans[winner["index"]]["plan_id"],
            reservation_id=reservation["reservation_id"],
            reservation_side_effects=1,
            committed_plan_side_effects=1,
            unchanged_on_replay_and_conflict=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--expected-source-digest", required=True)
    parser.add_argument("--expected-exe-sha256", required=True)
    parser.add_argument("--expected-zip-sha256", required=True)
    parser.add_argument("--port", type=int, default=6899)
    parser.add_argument("--race-port", type=int, default=6900)
    parser.add_argument("--seconds", type=int, default=1)
    parser.add_argument("--budget", type=int, default=60)
    args = parser.parse_args()
    args.exe = args.exe.resolve()
    args.output = args.output.resolve()
    assert not args.output.exists(), "Fresh output directory required"
    assert args.port != args.race_port
    assert 1 <= args.seconds <= 5 and args.budget >= 20
    stamp = json.loads((args.exe.parent / "_internal/glassflow/build-info.json").read_text(encoding="utf-8"))
    exe_hash = sha(args.exe.read_bytes())
    zip_hash = sha(args.exe.parent.with_suffix(".zip").read_bytes())
    assert exe_hash == args.expected_exe_sha256.lower()
    assert zip_hash == args.expected_zip_sha256.lower()
    assert stamp["commit"] == args.expected_commit
    assert stamp["source_digest"] == args.expected_source_digest.lower()
    args.output.mkdir(parents=True)
    report = {
        "scope": "developer_final_native_HTTP_not_closed_not_human_not_benchmark",
        "commit": stamp["commit"],
        "source_digest": stamp["source_digest"],
        "exe_sha256": exe_hash,
        "zip_sha256": zip_hash,
        "provider_calls": 0,
        "isolation": {"status": "not_run"},
        "plan_commit_race": {"status": "not_run"},
    }
    save(args.output / "build-info.json", stamp)
    for name, phase in (("isolation", isolation), ("plan_commit_race", concurrency)):
        try:
            phase(args, report[name])
        except Exception as exc:
            traceback.print_exc()
            report[name].update(status="FAIL", error_type=type(exc).__name__, error=str(exc))
        finally:
            save(args.output / "report.json", report)
            print(name, report[name]["status"], flush=True)
    assert sha(args.exe.read_bytes()) == exe_hash
    assert sha(args.exe.parent.with_suffix(".zip").read_bytes()) == zip_hash
    assert all(report[name]["status"] == "PASS" for name in ("isolation", "plan_commit_race")), report


if __name__ == "__main__":
    main()
