"""Bounded BasisWeb exam on real imported data. Only main(--live) reads the in-memory credential."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import tempfile
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from glassflow.main import create_app

from ..assistant.engine import AnswerCache
from ..assistant.local import TurnContext
from ..assistant.prompts import PROMPT_VERSION
from ..assistant.verifier import verify_answer
from ..providers.basisweb import API_URL, BasisWebProvider
from ..providers.policy import LONG_RETRY_AFTER_S, AIProfile, MemoryLedger, ModelRef
from ..providers.settings import EnvSecrets, build_runtime
from .live import CRITICAL, LiveBlocked, _cases, _check, _series, acceptance, preflight, selected_cooldown_s

MODEL = "gpt-6.1-terra"
CAP = 1_000_000
SECRET_ENV = "GLASSFLOW_NIGHT_BASISWEB_KEY"
ROOT = Path(__file__).resolve().parents[5]
FILES = ("1_ostatki/materials.csv", "1_ostatki/stock_open.csv", "1_ostatki/orders_open.csv",
         "2_assistant_crm/questions_open.csv", "2_assistant_crm/dialogs_open.csv",
         "2_assistant_crm/applications_open.csv", "2_assistant_crm/ksm_knowledge_base.json")
CONTROL = {"id": "night-transfer-control", "turns": [
    "Посчитайте общую стоимость прозрачного стекла 6 мм: 40 см × 250 мм, семнадцать деталей без обработки."
], "expect": {"numbers": [15810], "status": ["answered"]}}


class Evidence:
    def __init__(self, out, secret):
        out.mkdir(parents=True, exist_ok=False)
        self.directory, self.secret = out, secret

    def encode(self, value):
        data = json.dumps(value, ensure_ascii=False, indent=2, default=str)
        if self.secret:
            data = data.replace(json.dumps(self.secret, ensure_ascii=False)[1:-1], "[REDACTED]")
        return data

    def save(self, name, value):
        path = self.directory / name
        tmp = path.with_suffix(".tmp")
        tmp.write_text(self.encode(value) + "\n", encoding="utf-8")
        tmp.replace(path)

    def append(self, value):
        with (self.directory / "turns.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(self.encode(value).replace("\n", "") + "\n")


class QuotaCheckpointProvider(BasisWebProvider):
    """Policy already reserved full quota before generate. Persist its upper bound before network I/O."""

    def __init__(self, secret, evidence, transport=None):
        super().__init__(MODEL, secret, transport=transport)
        self.evidence = evidence
        self.client = None

    async def generate(self, request):
        self.evidence.save("quota.json", {"phase": "reserved_before_send", "cumulative_debit": self.client.quota_tokens_spent,
                                          "cap": CAP})
        return await super().generate(request)


def _import(client, pack: Path, changed: bool):
    files, hashes, control_id = [], {}, None
    for file in FILES:
        name = Path(file).name
        content = (pack / file).read_bytes()
        if changed and name.endswith(".json"):
            kb = json.loads(content)
            for product in kb["товары"]:
                old_id = product["id"]
                product["id"] = "live-" + hashlib.sha256(old_id.encode()).hexdigest()[:16]
                if product["название"] == "Стекло 6 мм прозрачное":
                    product["цена_за_м2_тг"] = 9300
                    control_id = product["id"]
            kb["товары"].reverse()
            assert control_id, "control SKU absent from supplied pack"
            content = json.dumps(kb, ensure_ascii=False).encode()
        hashes[name] = hashlib.sha256(content).hexdigest()
        files.append(("files", (name, content)))
    preview = client.post("/api/v1/imports/preview", files=files)
    preview.raise_for_status()
    assert not preview.json()["errors"], "invalid supplied pack"
    commit = client.post(f"/api/v1/imports/{preview.json()['import_id']}/commit", json={
        "name": "Night changed control" if changed else "Night open critical", "mode": "source",
    }, headers={"Idempotency-Key": f"night-import-{int(changed)}"})
    commit.raise_for_status()
    data = commit.json()
    return {"dataset_id": data["dataset_id"], "kb_version": data["kb_version"], "inputs": hashes,
            "control_product_id": control_id}


def _entries(entries):
    return [{name: getattr(entry, name) for name in (
        "call_id", "model_id", "provider", "attempt", "status", "error_kind", "latency_ms", "queue_ms",
        "input_tokens", "output_tokens", "cached_tokens", "thought_tokens", "cost_usd", "cost_source",
    )} for entry in entries]


def _stopping_reason(entries, runtime, llm):
    for entry in entries:
        if entry.error_kind in {"auth", "budget"}:
            return entry.error_kind
    error = llm.error if llm else None
    if error and error.kind in {"auth", "budget"}:
        return error.kind
    if error and error.kind == "rate_limit" and (error.retry_after_s or 0) > LONG_RETRY_AFTER_S:
        return "long_retry_after"
    if selected_cooldown_s(runtime, {MODEL}) > LONG_RETRY_AFTER_S:
        return "long_cooldown"
    return None


def _control_checks(pricing, control_id, kb_version):
    if pricing is None:
        return ["missing_quote"]
    expected = {"catalog_product_id": control_id, "length_mm": "400", "width_mm": "250", "quantity": "17",
                "price_basis": "per_m2"}
    errors = [f"wrong_{key}" for key, value in expected.items() if pricing.confirmed_parameters.get(key) != value]
    if pricing.total != 15810 or not pricing.complete or pricing.kb_version != kb_version:
        errors.append("wrong_total_or_source")
    return errors


def _turn(engine, case, repeat, index, context, ledger, runtime, offline, scope, evidence):
    text = case["turns"][index]
    before = len(ledger.entries)
    started = time.monotonic()
    result = asyncio.run(engine.turn(text, context, strategy="ai_first" if not offline else "hybrid", allow_ai=not offline))
    seconds = time.monotonic() - started
    llm = result.llm
    entries = ledger.entries[before:]
    facts = result.tool_context.facts if result.tool_context else result.local.facts
    user_text = " ".join(case["turns"][:index + 1])
    if index == len(case["turns"]) - 1:
        _, reasons, claims = _check(case, result.answer, result.status, facts, user_text)
    else:
        reasons, claims = [], verify_answer(result.answer, facts, user_text).unsupported
    if case["id"] == CONTROL["id"]:
        price = result.tool_context.last_quote if result.answer_path == "llm_tools" and result.tool_context else result.local.pricing
        reasons.extend(_control_checks(price, scope["control_product_id"], scope["kb_version"]))
    model_answer = (result.answer_path == "llm_tools" and result.provider == "basisweb" and result.model_id == MODEL
                    and not result.cache_hit and any(e.status == "ok" and e.model_id == MODEL for e in entries))
    row = {"case": case["id"], "repeat": repeat, "turn": index + 1, "dataset_id": scope["dataset_id"],
           "kb_version": scope["kb_version"], "text": text, "answer": result.answer, "status": result.status,
           "mode": result.mode, "execution_mode": "local" if offline else "model_first",
           "answer_path": result.answer_path, "cache_hit": result.cache_hit, "selected_model": model_answer,
           "model_id": result.model_id, "model_answered": bool(llm and llm.model_id == MODEL),
           "llm_status": llm.status if llm else None, "verifier_status": result.verifier_status,
           "verifier_reject_count": llm.verifier_reject_count if llm else 0,
           "verifier_repair_count": int(bool(llm and llm.repair_accepted and result.answer_path == "llm_tools")),
           "ok": not reasons and not claims, "reasons": reasons, "unsupported_shown_claims": claims,
           "seconds": round(seconds, 3), "calls": _entries(entries), "cost_usd": None,
           "cost_source": "included_quota_no_usd_report", "cumulative_quota": runtime.client.quota_tokens_spent if runtime else None,
           "model_tools": [{"tool": t.name, "arguments": t.arguments, "status": t.status, "error": t.error_code}
                           for t in (llm.executions if llm else [])]}
    evidence.append(row)
    if runtime:
        evidence.save("quota.json", {"phase": "settled", "cumulative_debit": runtime.client.quota_tokens_spent, "cap": CAP})
    print(f"{case['id']} r{repeat} turn{index + 1}: {row['answer_path']} ok={row['ok']} calls={len(entries)}", flush=True)
    return result.local.context, row, _stopping_reason(entries, runtime, llm) if runtime else None


def run(pack: Path, out: Path, *, secret: str | None, offline: bool, prior_debit: int, transport=None):
    evidence = Evidence(out, secret)
    ledger = MemoryLedger()
    profile = AIProfile(name="night-v3", primary=ModelRef(provider="basisweb", model_id=MODEL),
                        mode="free_only", budget_usd=0, included_quota_enabled=True, quota_token_budget=CAP,
                        max_concurrency=1, max_retries=0, max_output_tokens=256, max_tool_iterations=4,
                        request_timeout_s=45, turn_deadline_s=90, rpm=12, rpd=1000)
    env = {k: v for k, v in os.environ.items() if k != SECRET_ENV}
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, env=env, text=True).strip()
    runtime, preflight_result, stop = None, None, None
    report = {"sha": sha, "utc": datetime.now(UTC).isoformat(), "endpoint": API_URL, "model": MODEL,
              "paid": False, "kind": "offline" if offline else "live", "profile": profile.model_dump(mode="json"),
              "prior_debit": prior_debit, "prompt_version": PROMPT_VERSION, "planned_cases": 37}
    evidence.save("report.json", report | {"status": "RUNNING"})
    cases = _cases(CRITICAL)
    assert [case["id"] for case in cases] == CRITICAL
    planned = [(CONTROL, 1)] + [(case, repeat) for repeat in range(1, 4) for case in cases]
    runs, turns = [], []
    with tempfile.TemporaryDirectory(prefix="glassflow-night-live-") as tmp:
        with TestClient(create_app(Path(tmp), testing=True)) as http:
            http.get("/api/v1/session").raise_for_status()
            scopes = {label: _import(http, pack, changed) for label, changed in (("open", False), ("control", True))}
            report["imports"] = scopes
            if not offline:
                if not secret:
                    stop = "missing_ram_credential"
                else:
                    provider = QuotaCheckpointProvider(secret, evidence, transport=transport)
                    runtime = build_runtime(profile, EnvSecrets({"BASISWEB_API_KEY": secret}), prompt_version=PROMPT_VERSION,
                        ledger=ledger, env={}, providers_override={profile.primary.label: provider})
                    if not runtime.available:
                        stop = runtime.status
                    else:
                        runtime.client.quota_tokens_spent = prior_debit
                        provider.client = runtime.client
                        try:
                            preflight_result = preflight(runtime)
                        except LiveBlocked as exc:
                            stop = exc.reason
                        report["preflight_calls"] = _entries(ledger.entries)
                        evidence.save("quota.json", {"phase": "preflight_settled", "cumulative_debit": runtime.client.quota_tokens_spent,
                                                     "cap": CAP})
            service = http.app.state.intelligence_service
            service.runtime = runtime
            engines = {label: service._engine(service.catalog_for(scope["dataset_id"]), allow_ai=not offline)
                       for label, scope in scopes.items()}
            for engine in engines.values():
                engine.cache = AnswerCache(capacity=0)
            for case, repeat in planned:
                if stop:
                    break
                label = "control" if case["id"] == CONTROL["id"] else "open"
                context = TurnContext()
                series = []
                for index in range(len(case["turns"])):
                    if runtime:
                        cooldown = selected_cooldown_s(runtime, {MODEL})
                        if cooldown > LONG_RETRY_AFTER_S:
                            stop = "long_cooldown"
                            break
                        if cooldown > 0:
                            time.sleep(cooldown)
                    context, row, stop = _turn(engines[label], case, repeat, index, context, ledger, runtime,
                                               offline, scopes[label], evidence)
                    series.append(row)
                    turns.append(row)
                    if stop:
                        break
                if series:
                    last = series[-1].copy()
                    last["ok"] = all(row["ok"] for row in series) and len(series) == len(case["turns"])
                    last["selected_model"] = all(row["selected_model"] for row in series)
                    last["cache_hit"] = any(row["cache_hit"] for row in series)
                    if any(row["llm_status"] == "verifier_rejected" for row in series):
                        last.update(llm_status="verifier_rejected", model_answered=True)
                    runs.append(last)
    eval_entries = [entry for entry in ledger.entries if entry.purpose != "settings_check"]
    model_calls = sum(entry.latency_ms is not None for entry in eval_entries)
    successful_calls = sum(entry.status == "ok" for entry in eval_entries)
    decision = acceptance(runs, successful_calls, sum(bool(r["unsupported_shown_claims"]) for r in turns),
                          not_run=len(planned) - len(runs), stop_reason=stop)
    status = ("OFFLINE_PASS" if len(runs) == len(planned) and all(r["ok"] for r in runs) else "OFFLINE_FAIL") if offline else decision["status"]
    report.update(status=status, preflight=preflight_result, stop_reason=stop, acceptance=None if offline else decision,
                  finished_cases=len(runs), effective_correct=sum(row["ok"] for row in runs),
                  turn_paths=dict(Counter(row["answer_path"] for row in turns)),
                  rejected_events=sum(row["verifier_reject_count"] for row in turns),
                  accepted_repairs=sum(row["verifier_repair_count"] for row in turns),
                  latency_ms=_series([1000 * row["seconds"] for row in turns]), model_calls=model_calls, successful_calls=successful_calls,
                  cumulative_debit=runtime.client.quota_tokens_spent if runtime and runtime.client else prior_debit,
                  cost_usd=None, cost_source="included_quota_no_usd_report")
    evidence.save("report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, default=ROOT / "inputs" / "PACK_for_teams")
    parser.add_argument("--out", type=Path, required=True, help="fresh directory for this invocation")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--offline-check", action="store_true")
    parser.add_argument("--prior-debit", type=int, required=True, help="cumulative debit already used from this cycle")
    args = parser.parse_args()
    if not 0 <= args.prior_debit <= CAP:
        parser.error("prior debit must be between 0 and 1000000")
    secret = os.environ.get(SECRET_ENV) if args.live else None
    report = run(args.pack, args.out, secret=secret, offline=args.offline_check, prior_debit=args.prior_debit)
    print(f"{report['status']}: {report['finished_cases']}/37 cases, cumulative quota {report['cumulative_debit']}")
    return 0 if report["status"] in {"PASS", "OFFLINE_PASS"} else (2 if report["status"] == "BLOCKED" else 3)


if __name__ == "__main__":
    raise SystemExit(main())
