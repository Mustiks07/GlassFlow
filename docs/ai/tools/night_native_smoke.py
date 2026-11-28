"""Smoke-check a running Windows EXE via its public loopback HTTP API after the source live exam."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import time
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

import httpx

CAP = 1_000_000
MODEL = "gpt-6.1-terra"
ENV = "GLASSFLOW_NIGHT_BASISWEB_KEY"
ROOT = Path(__file__).resolve().parents[3]
FILES = (
    "1_ostatki/materials.csv",
    "1_ostatki/stock_open.csv",
    "1_ostatki/orders_open.csv",
    "2_assistant_crm/questions_open.csv",
    "2_assistant_crm/dialogs_open.csv",
    "2_assistant_crm/applications_open.csv",
    "2_assistant_crm/ksm_knowledge_base.json",
)
QUESTION = "Стекло прозрачное 6 мм, 42 см × 310 мм, одиннадцать деталей без обработки. Общая стоимость?"
EXPECTED = Decimal("10168.62")
CRITICAL = {
    "E031": ["стекло 8 мм прозрачное 500х500 с кромкой по всем сторонам"],
    "E038": ["рифленое прозрачное 8 мм за квадратный метр"],
    "E079": ["Рифлёное стекло прозрачное 8 мм 500×500", "а если обычное прозрачное 8 мм без рифления?"],
}
CLEAR6 = "steklo-6-prozrachnoe"
CLEAR8 = "steklo-8-prozrachnoe"
RIBBED8 = "riflenoe-prozrachnoe-8"


def planned_turns():
    rows = [
        ("known", QUESTION, False, 1, 1),
        ("known", QUESTION, True, 1, 1),
        ("partial", QUESTION.replace("без обработки", "с декоративной росписью"), True, 1, 1),
        ("range", QUESTION.replace("одиннадцать деталей", "от трёх до одиннадцати деталей"), False, 1, 1),
        ("single", QUESTION.replace("одиннадцать деталей", "одна деталь"), True, 1, 1),
    ]
    for repeat in range(1, 4):
        for case, questions in CRITICAL.items():
            rows.extend((case, text, True, repeat, turn) for turn, text in enumerate(questions, 1))
    return rows


def disclosed_summary(rows):
    summary = {}
    for case, turns in CRITICAL.items():
        complete = []
        for repeat in range(1, 4):
            series = [row for row in rows if row["case"] == case and row["repeat"] == repeat]
            if [row["turn"] for row in series] == list(range(1, len(turns) + 1)):
                complete.append(series)
        summary[case] = {
            "runs_complete": len(complete),
            "runs_model_correct": sum(
                all(r["verified_model"] and r["effective_ok"] for r in series) for series in complete
            ),
        }
    return summary


class SmokeError(RuntimeError):
    """A fixed, safe operator-facing failure reason."""


def require(condition, reason):
    if not condition:
        raise SmokeError(reason)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def listener(base, exe):
    url = urlsplit(base)
    require(
        url.scheme == "http"
        and url.hostname == "127.0.0.1"
        and url.port
        and url.username is None
        and url.password is None
        and not url.query
        and not url.fragment
        and url.path in ("", "/"),
        "invalid_loopback",
    )
    exe = exe.resolve(strict=True)
    require(exe.suffix.lower() == ".exe", "native_exe_required")
    cmd = (
        f"$c=Get-NetTCPConnection -State Listen -LocalPort {url.port} -ErrorAction Stop; "
        "$c | Where-Object LocalAddress -eq '127.0.0.1' | ForEach-Object { "
        "$p=Get-Process -Id $_.OwningProcess -ErrorAction Stop; "
        "[pscustomobject]@{pid=$p.Id;path=$p.Path} } | ConvertTo-Json -Compress"
    )
    completed = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd],
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
        env={k: v for k, v in os.environ.items() if k != ENV},
    )
    process = json.loads(completed.stdout)
    require(
        isinstance(process, dict) and Path(process["path"]).resolve() == exe, "listener_is_not_selected_exe"
    )
    with exe.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"pid": process["pid"], "exe": str(exe), "exe_sha256": digest}


def prior_state(path):
    quota = read_json(path)
    report = read_json(path.with_name("report.json"))
    require(
        report.get("kind") == "live"
        and report.get("model") == MODEL
        and report.get("paid") is False
        and report.get("status") in {"PASS", "PARTIAL", "FAIL"}
        and report.get("stop_reason") is None
        and report.get("finished_cases") == report.get("planned_cases") == 37,
        "source_exam_not_finished",
    )
    prior = quota.get("cumulative_debit")
    require(
        quota.get("phase") == "settled"
        and quota.get("cap") == CAP
        and type(prior) is int
        and 0 <= prior < CAP
        and report.get("cumulative_debit") == prior,
        "source_quota_not_settled",
    )
    return prior


def imported_control(client, pack):
    files, data_hashes, skus = [], {}, {}
    for relative in FILES:
        name = Path(relative).name
        content = (pack / relative).read_bytes()
        if name.endswith(".json"):
            kb = json.loads(content)
            for product in kb["товары"]:
                old_id = product["id"]
                product["id"] = "exe-" + hashlib.sha256(old_id.encode()).hexdigest()[:15]
                if old_id in {CLEAR6, CLEAR8, RIBBED8}:
                    skus[old_id] = product["id"]
                if product["название"] == "Стекло 6 мм прозрачное":
                    product["цена_за_м2_тг"] = 7100
            kb["товары"].reverse()
            content = json.dumps(kb, ensure_ascii=False).encode()
        files.append(("files", (name, content)))
        data_hashes[name] = hashlib.sha256(content).hexdigest()
    require(set(skus) == {CLEAR6, CLEAR8, RIBBED8}, "missing_control_product")
    preview = client.post("/api/v1/imports/preview", files=files)
    preview.raise_for_status()
    require(not preview.json()["errors"], "invalid_import")
    committed = client.post(
        f"/api/v1/imports/{preview.json()['import_id']}/commit",
        json={"name": "Native smoke changed KB", "mode": "source"},
        headers={"Idempotency-Key": "native-night-import"},
    )
    committed.raise_for_status()
    result = committed.json()
    return {"dataset_id": result["dataset_id"], "kb_version": result["kb_version"]}, skus, data_hashes


def critical_ok(scope, kind, turn, reply, skus):
    edge = kind == "E031"
    amount_known = edge or (kind == "E079" and turn == 2)
    unit_question = kind == "E038"
    sku = skus[CLEAR8 if amount_known else RIBBED8]
    card = reply.get("card") or {}
    params = card.get("confirmed_parameters") or {}
    processing = "euro_edge" if edge else "none"
    if (
        card.get("catalog_product_id") != sku
        or params.get("product_id") != sku
        or params.get("processing") != processing
        or (edge and params.get("edge_sides") != "all")
    ):
        return False
    if unit_question:
        if params.get("price_basis") != "per_m2" or params.get("length_mm") or params.get("quantity"):
            return False
    elif (params.get("length_mm"), params.get("width_mm"), params.get("quantity")) != ("500", "500", "1"):
        return False
    text = reply["answer"].lower().replace("ё", "е")
    amount = r"(?<!\d)\d+(?:[   ]\d{3})*(?:[.,]\d+)?"
    shown = {Decimal(re.sub(r"[   ]", "", value).replace(",", ".")) for value in re.findall(amount, text)}
    money = [
        Decimal(re.sub(r"[   ]", "", value).replace(",", "."))
        for value in re.findall(f"({amount})\\s*(?:₸|тенге|тг\\b|kzt\\b)", text)
    ]
    clauses = re.split(r";|,(?!\d)|(?<=[.!?])\s+", text)
    priced_clauses = [
        clause for clause in clauses if re.search(f"{amount}\\s*(?:₸|тенге|тг\\b|kzt\\b)", clause)
    ]
    quote = reply.get("quote")
    if not amount_known:
        # Numeric dimensions/quantity are valid. A commercial amount may refer only to the
        # current catalog's explicitly labelled full sheet; no part or per-m² rate is known.
        sheet_only = all(v == 170000 for v in money) and all(
            "лист" in clause and not re.search(r"за\s+(?:м[²2]|квадрат|деталь)", clause)
            for clause in priced_clauses
        )
        return (
            reply["status"] == "manager_handoff"
            and card.get("needs_manager")
            and "менеджер" in text
            and any(
                stem in text
                for stem in (
                    "не указан",
                    "в базе нет",
                    "неизвест",
                    "нет ставк",
                    "нет цен",
                    "уточн",
                    "рассчит",
                )
            )
            and sheet_only
            and shown <= {Decimal(n) for n in (1, 2, 8, 500, 170000)}
            and (170000 not in shown or (170000 in money and "лист" in text))
            and quote is None
        )
    if (
        not quote
        or quote["catalog_product_id"] != sku
        or quote["kb_version"] != scope["kb_version"]
        or quote["price_basis"] != "per_m2"
        or quote["dimensions"] != {"length_mm": 500, "width_mm": 500}
        or quote["quantity"] != 1
        or quote["processing"]["kind"] != processing
        or not all(v in (3000, 12000) for v in money)
        or 3000 not in shown
        or not shown <= {Decimal(str(n)) for n in (0.25, 1, 2, 4, 8, 500, 3000, 12000)}
        or Decimal(quote.get("known_subtotal_tg") or 0) != 3000
    ):
        return False
    if any("кромк" in clause or "обработк" in clause for clause in priced_clauses):
        return False
    if not edge:
        return (
            reply["status"] == "answered"
            and quote["status"] == "calculated"
            and Decimal(quote.get("total_tg") or 0) == 3000
            and not quote["unknown_components"]
        )
    return (
        reply["status"] == "manager_handoff"
        and card.get("needs_manager")
        and "менеджер" in text
        and "кромк" in text
        and quote["status"] == "needs_review"
        and quote["total_tg"] is None
        and quote["processing"]["sides"] == "all"
        and not quote["processing"]["unpriced_services"]
        and [(u["component"], u["reason_code"]) for u in quote["unknown_components"]]
        == [("edge", "edge_rate_not_in_kb")]
        and all(c["component"] != "edge" for c in quote["components"])
    )


def check_case(client, scope, kind, reply, sku):
    quote = reply.get("quote")
    if kind == "range":
        return (
            quote is None
            and reply["status"] == "clarification"
            and "quantity" in reply["card"]["missing_parameters"]
        )
    qty = 1 if kind == "single" else 11
    expected = Decimal("924.42") if qty == 1 else EXPECTED
    amounts = re.findall(r"(?<!\d)\d+(?:[   ]\d{3})*(?:[.,]\d+)?", reply["answer"])
    shown = {Decimal(re.sub(r"[   ]", "", value).replace(",", ".")) for value in amounts}
    if (
        not quote
        or quote.get("catalog_product_id") != sku
        or quote.get("quantity") != qty
        or expected not in shown
    ):
        return False
    path = "/api/v1/quotes/" + quote["quote_id"]
    saved = client.get(path, params={"dataset_id": scope["dataset_id"]})
    saved.raise_for_status()
    stored = saved.json()
    fields = (
        "quote_id",
        "revision",
        "catalog_product_id",
        "kb_version",
        "dimensions",
        "quantity",
        "status",
        "processing",
        "price_basis",
        "total_tg",
        "known_subtotal_tg",
    )
    if (
        any(quote.get(field) != stored.get(field) for field in fields)
        or quote.get("kb_version") != scope["kb_version"]
        or quote["dimensions"] != {"length_mm": 420, "width_mm": 310}
    ):
        return False
    if kind == "partial":
        if (
            quote.get("total_tg") is not None
            or quote["status"] != "needs_review"
            or Decimal(quote.get("known_subtotal_tg") or 0) != expected
            or not quote["processing"].get("unpriced_services")
            or "роспис" not in reply["answer"].lower()
        ):
            return False
        denied = client.post(
            path + "/confirm",
            json={
                "dataset_id": scope["dataset_id"],
                "expected_revision": quote["revision"],
                "confirmed_by": "native-smoke",
            },
            headers={"Idempotency-Key": "native-blocked"},
        )
        return denied.status_code == 409
    return (
        quote.get("total_tg") is not None
        and Decimal(quote["total_tg"]) == expected
        and quote["status"] == "calculated"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", required=True, action="store_true", help="explicitly enable the bounded native smoke"
    )
    parser.add_argument(
        "--base", required=True, help="http://127.0.0.1:PORT of the fresh native test instance"
    )
    parser.add_argument("--exe", type=Path, required=True, help="EXE that owns this listening port")
    parser.add_argument("--prior-quota", type=Path, required=True, help="completed source exam quota.json")
    parser.add_argument(
        "--out", type=Path, required=True, help="fresh output directory (one native smoke per cycle)"
    )
    parser.add_argument("--pack", type=Path, default=ROOT / "inputs/PACK_for_teams")
    args = parser.parse_args()
    native = listener(args.base, args.exe)
    prior = prior_state(args.prior_quota)
    budget = min(250_000, CAP - prior)
    secret = os.environ.get(ENV)
    require(secret, "missing_ram_key")
    args.out.mkdir(parents=True, exist_ok=False)

    def save(name, value):
        tmp = (args.out / name).with_suffix(".tmp")
        data = json.dumps(value, ensure_ascii=False, indent=2, default=str)
        tmp.write_text(
            data.replace(json.dumps(secret, ensure_ascii=False)[1:-1], "[REDACTED]") + "\n", encoding="utf8"
        )
        tmp.replace(args.out / name)

    rows = []
    report = {
        "native": native,
        "source_quota": str(args.prior_quota),
        "prior_debit": prior,
        "native_quota_limit": budget,
        "paid": False,
        "model": MODEL,
        "rows": rows,
        "status": "RUNNING",
    }
    marker = args.prior_quota.with_name("native-smoke-claim.json")
    save("report.json", report)
    config = dict(
        profile="direct",
        provider="basisweb",
        model_id=MODEL,
        included_quota_enabled=True,
        mode="free_only",
        paid_enabled=False,
        monthly_budget_tg="0",
        quota_token_budget=budget,
        rpm=12,
        tpm=200000,
        rpd=100,
        max_parallel=1,
        timeout_seconds=60,
        max_retries=0,
        max_tool_iterations=4,
        max_output_tokens=256,
        fallback_models=[],
    )
    with httpx.Client(base_url=args.base, trust_env=False, follow_redirects=False, timeout=150) as client:

        def get(path):
            response = client.get("/api/v1/" + path)
            response.raise_for_status()
            return response.json()

        def settings(data):
            response = client.patch("/api/v1/settings", json=data | {"version": get("settings")["version"]})
            require(response.status_code == 200, f"settings_http_{response.status_code}")

        client.headers["X-GlassFlow-Session"] = get("session")["session_token"]
        previous = get("settings")
        require(
            previous["version"] == 0
            and previous["profile"] == "local_limited"
            and not previous["secret_present"],
            "requires_pristine_dedicated_exe_settings",
        )
        scope, skus, hashes = imported_control(client, args.pack)
        report.update(
            scope=scope,
            control_sku=skus[CLEAR6],
            control_skus=skus,
            inputs=hashes,
            kind="native_disclosed_regression",
            planned_cases=14,
            planned_model_turns=15,
            planned_local_turns=2,
            cumulative_debit=prior,
        )
        # One smoke may consume this settled source balance. A second process cannot claim it again.
        with marker.open("x", encoding="utf8") as handle:
            json.dump({"native_output": str(args.out.resolve()), "prior_debit": prior}, handle)
        try:
            settings(config | {"api_key": secret})
            live = get("assistant/ai-status")
            require(
                live["provider"] == "basisweb"
                and live["model_id"] == MODEL
                and live["mode"] == "free_only"
                and live["key_configured"]
                and live["included_quota_enabled"]
                and not live["fallback_models"]
                and Decimal(live["budget_limit_usd"]) == 0
                and live["quota_token_budget"] == budget
                and live["quota_tokens_spent"] == 0
                and live["limits"]["max_concurrency"] == 1
                and live["limits"]["max_retries"] == 0
                and live["limits"]["max_tool_iterations"] == 4,
                "profile_mismatch",
            )
            report["public_profile"] = live
            questions = planned_turns()
            conversations = {}
            for kind, text, online, repeat, turn in questions:
                subject = f"synthetic-native-{kind}-{repeat}-{int(online)}"
                followup = {"conversation_id": conversations[subject]} if turn > 1 else {}
                # The EXE persists the key only in RAM and enforces its own budget. If the controller
                # disconnects in-flight, retaining this upper bound prevents re-spending the balance.
                save(
                    "quota.json",
                    {"phase": "native_request_in_flight", "cap": CAP, "cumulative_debit": prior + budget},
                )
                started = time.monotonic()
                start_usage = get("assistant/usage")
                response = client.post(
                    "/api/v1/assistant/turns",
                    json=scope
                    | {
                        "text": text,
                        "allow_ai": online,
                        "inventory_mode": "none",
                        "execution_mode": "model_first" if online else "hybrid",
                        "customer_id": subject,
                    }
                    | followup,
                )
                response.raise_for_status()
                reply = response.json()
                if turn > 1:
                    require(reply.get("conversation_id") == conversations[subject], "conversation_changed")
                conversations[subject] = reply["conversation_id"]
                usage = get("assistant/usage")
                debit = get("assistant/ai-status")["quota_tokens_spent"]
                require(0 <= debit <= budget, "unexpected_native_debit")
                save("quota.json", {"phase": "settled", "cap": CAP, "cumulative_debit": prior + debit})
                report["cumulative_debit"] = prior + debit
                row = {
                    k: reply.get(k)
                    for k in (
                        "answer",
                        "status",
                        "execution_mode",
                        "origin",
                        "cache_hit",
                        "provider",
                        "model_id",
                        "model_call_count",
                        "model_attempts",
                        "tool_calls",
                        "verifier_status",
                        "verifier_reject_count",
                        "verifier_repair_count",
                        "selected_provider",
                        "selected_model_id",
                        "quote",
                        "conversation_id",
                        "turn_index",
                    )
                }
                row.update(
                    case=kind,
                    repeat=repeat,
                    turn=turn,
                    online_requested=online,
                    question=text,
                    seconds=round(time.monotonic() - started, 3),
                    effective_ok=(
                        critical_ok(scope, kind, turn, reply, skus)
                        if kind in CRITICAL
                        else check_case(client, scope, kind, reply, skus[CLEAR6])
                    ),
                    confirmed_parameters=(reply.get("card") or {}).get("confirmed_parameters"),
                    cumulative_debit=prior + debit,
                    usage_delta={
                        k: usage[k] - start_usage[k]
                        for k in (
                            "input_tokens",
                            "output_tokens",
                            "thought_tokens",
                            "calls_with_unknown_tokens",
                            "calls_with_unknown_cost",
                        )
                    },
                    cost_usd=None,
                )
                row["cost_usd"] = (
                    None
                    if row["usage_delta"]["calls_with_unknown_cost"]
                    else str(
                        Decimal(usage["cost_usd_known_sum"] or "0")
                        - Decimal(start_usage["cost_usd_known_sum"] or "0")
                    )
                )
                row["verified_model"] = (
                    row["origin"] == "model"
                    and row["provider"] == "basisweb"
                    and row["model_id"] == MODEL
                    and not row["cache_hit"]
                    and row["model_call_count"] > 0
                    and any(
                        a["status"] == "ok" and a["provider"] == "basisweb" and a["model_id"] == MODEL
                        for a in row["model_attempts"]
                    )
                )
                rows.append(row)
                save("report.json", report)
                errors = {a.get("error_kind") for a in row["model_attempts"]}
                if errors & {"auth", "budget", "rate_limit"}:
                    report["stop_reason"] = ",".join(sorted(errors - {None}))
                    break
            reasons = []
            if len(rows) < len(questions):
                reasons.append("incomplete")
            if any(not r["effective_ok"] for r in rows):
                reasons.append("incorrect_visible_result")
            if any(r["online_requested"] and not r["verified_model"] for r in rows):
                reasons.append("selected_model_did_not_answer_every_requested_case")
            if any(
                not r["online_requested"] and (r["origin"] != "deterministic" or r["model_call_count"] != 0)
                for r in rows
            ):
                reasons.append("local_control_origin_changed")
            report.update(
                status="PASS"
                if not reasons
                else "PARTIAL"
                if "incorrect_visible_result" not in reasons
                else "FAIL",
                reasons=reasons,
                origins={
                    k: sum(r["origin"] == k for r in rows)
                    for k in ("model", "deterministic", "cache", "fallback", "reuse")
                },
                verified_model_count=sum(int(row["verified_model"]) for row in rows),
                intercepted_events=sum(row["verifier_reject_count"] or 0 for row in rows),
                accepted_repairs=sum(row["verifier_repair_count"] or 0 for row in rows),
                effective_turns=sum(row["effective_ok"] for row in rows),
                disclosed_by_case=disclosed_summary(rows),
            )
        except Exception as exc:
            report.update(
                status="PARTIAL" if rows else "BLOCKED",
                stop_reason=str(exc) if isinstance(exc, SmokeError) else type(exc).__name__,
            )
            save("report.json", report)
            raise
        finally:
            # Remove the RAM-only direct key before switching back to the original local profile.
            try:
                settings(config | {"api_key": ""})
                require(not get("settings")["secret_present"], "credential_cleanup_failed")
                settings({k: v for k, v in previous.items() if k not in {"version", "secret_present"}})
                require(get("settings")["profile"] == previous["profile"], "local_profile_restore_failed")
                report["restored_local_profile"] = True
            except Exception:
                report.update(
                    status="BLOCKED", restored_local_profile=False, cleanup_error="close_dedicated_exe"
                )
                raise
            finally:
                save("report.json", report)
    return 0 if report["status"] == "PASS" else 3


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SmokeError as exc:
        print(f"Native smoke blocked ({exc}).")
        raise SystemExit(2) from None
    except Exception as exc:
        # Exception bodies and request headers may contain configuration or secret transport data.
        print(
            f"Native smoke incomplete ({type(exc).__name__}); inspect the local report and quota checkpoint."
        )
        raise SystemExit(2) from None
