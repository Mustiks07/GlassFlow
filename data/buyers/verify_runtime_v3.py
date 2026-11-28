"""Check the preserved v3 registry against a running real GlassFlow service.

Creates an isolated demo dataset and a five-second rehearsal run, never touches
an existing workspace. This verifies import/matching/export, not buyer demand.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    report = {"scope": "Real HTTP, SQLite and worker; new registry and actual five-card export. Not procurement confirmation or full benchmark.", "status": "incomplete"}
    with httpx.Client(base_url=args.url, timeout=60) as client:
        client.get("/api/v1/session").raise_for_status()

        def post(route, body=None, **kwargs):
            response = client.post("/api/v1" + route, json=body,
                                   headers={"Idempotency-Key": f"buyers-v3:{time.time_ns()}"}, **kwargs)
            response.raise_for_status()
            return response.json()

        source = post("/datasets/demo")
        report["dataset_id"] = source["dataset_id"]
        registry = post("/buyers/import", params={"dataset_id": source["dataset_id"]}, files={
            "file": ("buyers.independent-v3.csv", (ROOT / "buyers.independent-v3.csv").read_bytes(), "text/csv"),
            "evidence": ("evidence.independent-v3.json", (ROOT / "evidence.independent-v3.json").read_bytes(), "application/json"),
        })
        assert registry["status"] == "verified" and registry["count"] == 50, registry
        report["registry"] = registry
        run = post("/runs", {
            "dataset_id": source["dataset_id"], "modules": ["cutting", "assistant", "quality", "crm", "cards"],
            "config_version": "next-buyers-v3-runtime", "ai_profile": "local_limited",
            "solver_config": {"profile": "quick", "seed": 71, "workers": 1, "time_limit_seconds": 5, "minimum_free_remnants": 5},
            "buyer_registry_version": registry["version"], "total_budget_seconds": 60, "export_reserve_seconds": 5,
        })
        report["run_id"] = run["run_id"]
        deadline = time.monotonic() + 85
        while time.monotonic() < deadline:
            response = client.get(f"/api/v1/runs/{run['run_id']}")
            response.raise_for_status()
            view = response.json()
            if len(view["jobs"]) == 5 and all(job["state"] in {"completed", "failed", "cancelled", "interrupted"} for job in view["jobs"]):
                break
            time.sleep(0.2)
        report["jobs"] = [{"job_id": job["job_id"], "stage": job["stage"], "state": job["state"]} for job in view["jobs"]]
        exported = post(f"/runs/{run['run_id']}/export")
        report["export"] = exported
        report["sha256"] = {}
        downloads = {}
        for name, route in exported["files"].items():
            response = client.get(route)
            response.raise_for_status()
            downloads[name] = response.content
            (args.out / name).write_bytes(response.content)
            report["sha256"][name] = hashlib.sha256(response.content).hexdigest()
        assert exported["status"] == "ready", exported
        required = {"solution.csv", "sale_cards.csv", "answers.csv", "picks.csv", "verdicts.csv"}
        assert required <= set(downloads)
        cards = list(csv.DictReader(io.StringIO(downloads["sale_cards.csv"].decode("utf-8"))))
        assert len(cards) == 5
        names = {row["name"] for row in csv.DictReader((ROOT / "buyers.independent-v3.csv").open(encoding="utf-8"))}
        report["card_fields"] = list(cards[0])
        report["cards"] = cards
        for card in cards:
            buyer_field = next(field for field in card if "top3" in field)
            matched = card[buyer_field].split(";")
            assert len(matched) == len(set(matched)) == 3 and set(matched) <= names, card
        report["status"] = "passed"
        report["elapsed_seconds"] = round(time.monotonic() - started, 3)
        (args.out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "run_id": report["run_id"], "cards": len(cards), "seconds": report["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
