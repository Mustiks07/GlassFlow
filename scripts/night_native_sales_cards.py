"""Native v4 sales-card protocol; separates working cards from historical accepted bytes."""

import argparse
import csv
import io
import json
import re
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

from night_native_additional import import_files, native, original_files, run, save, sha


def registry(http, dataset_id, csv_raw, evidence_raw):
    result = http.post(
        "/buyers/import",
        params={"dataset_id": dataset_id},
        files={
            "file": ("buyers.independent-v4.csv", csv_raw),
            "evidence": ("evidence.independent-v4.json", evidence_raw),
        },
    )
    assert result["status"] == "verified" and result["count"] == 50, result
    return result


def independent_price(card, original, materials):
    material = materials[original["material_id"]]
    full_value = (
        Decimal(original["длина_мм"])
        * Decimal(original["ширина_мм"])
        * Decimal(material["цена_нового_стекла_тг_за_м2"])
        / Decimal(1_000_000)
    )
    amount, factor = Decimal(card["price_tg"]), Decimal(card["factor"])
    assert Decimal(".30") <= factor <= Decimal(".70")
    assert full_value * Decimal(".30") <= amount <= full_value * Decimal(".70")
    assert abs(amount - full_value * factor) <= Decimal(".005")
    assert re.fullmatch(r"\d+\.\d{2,12}", card["price_tg"])
    return {
        "full_original_value_tg": str(full_value),
        "factor": str(factor),
        "price_tg": str(amount),
        "inside_exact_decimal_bounds_after_rounding": True,
    }


def working_csv(http, dataset_id, cards, destination, *, expected=200):
    body = {
        "dataset_id": dataset_id,
        "cards": [{"card_id": card["card_id"], "expected_version": card["version"]} for card in cards],
    }
    response = http.client.post(
        "/api/v1/sale-cards/export",
        json=body,
        headers={"Idempotency-Key": "same-read-export-key-must-not-replay-stale-bytes"},
    )
    http.trace.append(
        {
            "method": "POST",
            "path": "/sale-cards/export",
            "status": response.status_code,
            "request_sha256": sha(response.request.content),
            "response_sha256": sha(response.content),
        }
    )
    save(http.directory / "http-fingerprints.json", http.trace)
    save(destination.with_suffix(".request.json"), body)
    assert response.status_code == expected, (response.status_code, response.text[:2000])
    if expected != 200:
        assert response.headers["content-type"].startswith("application/json")
        assert "content-disposition" not in response.headers
        assert not response.content.startswith(b"remnant_id,")
        save(destination.with_suffix(".error.json"), response.json())
        return response.json()
    assert response.headers["content-type"].startswith("text/csv")
    assert "GlassFlow-working-sale-cards.csv" in response.headers["content-disposition"]
    assert not response.content.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" in response.content
    rows = list(csv.DictReader(io.StringIO(response.text, newline="")))
    fields = ["remnant_id", "title", "price_tg", "description", "target_buyer", "top3_buyers"]
    assert rows == [
        {key: ";".join(card[key]) if key == "top3_buyers" else card[key] for key in fields} for card in cards
    ]
    destination.write_bytes(response.content)
    return sha(response.content)


def application_fits(match, proof, material, dims):
    for application in proof.get("applications", []):
        if match["material_id"] not in application["material_ids"]:
            continue
        low, high = application["min_dimensions"], application.get("max_dimensions")
        fits = any(
            length >= low["length_mm"]
            and width >= low["width_mm"]
            and (high is None or length <= high["length_mm"] and width <= high["width_mm"])
            for length, width in (
                (dims["length_mm"], dims["width_mm"]),
                (dims["width_mm"], dims["length_mm"]),
            )
        )
        if not fits or material["закалённое"] == "1" and application["requires_cutting"]:
            continue
        if application["application"] == "mirror_interior" and "зеркал" not in material["название"].lower():
            continue
        if (match["activity"], match["source_url"], match["checked_at"], match["dimensions_basis"]) == (
            application["activity"],
            application["source_url"],
            application["checked_at"],
            application["dimensions_basis"],
        ):
            return True
    return False


def check_card(card, plan, originals, materials, buyers, proofs, current, version):
    rid = card["remnant_id"]
    original, material = originals[rid], materials[originals[rid]["material_id"]]
    assert card["status"] == "ready" and card["matching_policy"] == "evidence-v1"
    assert card["plan_id"] == plan["plan_id"] and card["plan_revision"] == plan["revision"]
    assert card["buyer_registry_version"] == version
    assert rid in plan["free_original_remnant_ids"]
    assert rid not in {row["remnant_id"] for row in plan["placements"] if row["remnant_id"] != "NEW"}
    dims = {"length_mm": int(original["длина_мм"]), "width_mm": int(original["ширина_мм"])}
    assert current["dimensions"] == dims and current["material_id"] == original["material_id"]
    assert current["original"] and current["origin"] == "source"
    assert current["status"] == "available" and current["active_reservation_id"] is None
    assert card["remnant_version"] == current["version"]
    assert len(card["top3_buyers"]) == len(set(card["top3_buyers"])) == 3
    assert len(card["top3_buyer_ids"]) == len(set(card["top3_buyer_ids"])) == 3
    assert len(card["buyer_matches"]) == 3
    assert [match["name"] for match in card["buyer_matches"]] == card["top3_buyers"]
    assert [match["buyer_id"] for match in card["buyer_matches"]] == card["top3_buyer_ids"]
    assert card["target_buyer"] == card["top3_buyers"][0]
    assert len({proofs[name]["entity_id"] for name in card["top3_buyers"]}) == 3
    for match in card["buyer_matches"]:
        buyer, proof = buyers[match["name"]], proofs[match["name"]]
        assert match["buyer_id"] == buyer["buyer_id"]
        assert match["registry_version"] == version and match["remnant_id"] == rid
        assert match["dimensions"] == dims and match["remnant_version"] == current["version"]
        assert match["material_id"] == original["material_id"]
        assert match["source_url"] == buyer["source_url"] == proof["source_url"]
        parsed = urlsplit(match["source_url"])
        assert parsed.scheme in {"http", "https"} and parsed.hostname and "." in parsed.hostname
        assert proof["profile"] and proof["confirmation"] and proof["reviewer"]
        assert match["interest_confirmed"] is False and match["constraints"]
        assert application_fits(match, proof, material, dims)
        assert any("Нет подтверждения интереса" in text for text in match["constraints"])
    primary = card["buyer_matches"][0]
    for fragment in (
        material["название"],
        str(material["толщина_мм"]),
        f"{dims['length_mm']}×{dims['width_mm']}",
        primary["name"],
        primary["activity"],
        primary["source_url"],
        primary["checked_at"],
        primary["dimensions_basis"],
        *primary["constraints"],
    ):
        assert fragment in card["description"], (rid, fragment)
    assert "Гипотеза" in card["description"] and "Ограничения" in card["description"]
    return independent_price(card, original, materials)


def execute(args, result):
    csv_raw, proof_raw = args.registry_csv.read_bytes(), args.registry_evidence.read_bytes()
    assert sha(csv_raw) == args.expected_registry_csv_sha256.lower()
    assert sha(proof_raw) == args.expected_registry_evidence_sha256.lower()
    evidence = json.loads(proof_raw)
    assert evidence["transform_version"] == "independent-semantic-v4-2026-11-29"
    proofs = {row["name"]: row for row in evidence["records"]}
    assert len(proofs) == 50
    result["registry_csv_sha256"] = sha(csv_raw)
    result["registry_evidence_sha256"] = sha(proof_raw)
    result["public_profiles_scope"] = "v4 reviewed public evidence consistency; no new web check or outreach"
    with native(args, "sales-cards", args.port, result) as (http, directory):
        files = original_files()
        source = import_files(http, directory / "inputs", files, "Original immutable sales history source")
        source_registry = registry(http, source["dataset_id"], csv_raw, proof_raw)
        historical_dir = directory / "historical-accepted"
        historical_dir.mkdir()
        historical = run(http, source["dataset_id"], source_registry["version"], args, historical_dir)
        archive_url = historical["delivery"]["archive_url"]
        archive = http.client.get(archive_url)
        archive.raise_for_status()
        (historical_dir / "accepted.zip").write_bytes(archive.content)
        historical_zip_sha = sha(archive.content)
        workspace = http.post(
            f"/datasets/{source['dataset_id']}/working-copy", {"name": "Mutable sales stale-card protocol"}
        )
        d = workspace["dataset_id"]
        buyer_registry = registry(http, d, csv_raw, proof_raw)
        buyers = {
            row["name"]: row
            for row in http.get(
                "/buyers", params={"dataset_id": d, "version": buyer_registry["version"], "limit": 200}
            )
        }
        job = http.post(
            "/cutting/solve",
            {
                "dataset_id": d,
                "config": {
                    "profile": "quick",
                    "time_limit_seconds": args.seconds,
                    "workers": 1,
                    "minimum_free_remnants": 5,
                },
            },
        )
        import time

        deadline = time.monotonic() + 60
        while job["state"] in {"queued", "running"}:
            assert time.monotonic() < deadline
            time.sleep(0.3)
            job = http.get("/jobs/" + job["job_id"])
        assert job["state"] == "completed", job
        plan = job["result"]
        current = http.get("/remnants", params={"dataset_id": d, "limit": 200})
        assert len(current) == 200
        used = {row["remnant_id"] for row in plan["placements"] if row["remnant_id"] != "NEW"}
        assert used <= {row["remnant_id"] for row in current}
        committed = http.post(
            f"/plans/{plan['plan_id']}/commit",
            {
                "dataset_id": d,
                "plan_revision": plan["revision"],
                "expected_remnant_versions": {
                    row["remnant_id"]: row["version"] for row in current if row["remnant_id"] in used
                },
                "owner_context": "native-sales-plan-owner",
            },
        )
        assert committed["plan"]["status"] == "committed"
        plan = http.get("/plans/" + plan["plan_id"], params={"dataset_id": d})
        assert plan["status"] == "committed"
        create_body = {
            "dataset_id": d,
            "plan_id": plan["plan_id"],
            "plan_revision": plan["revision"],
            "buyer_registry_version": buyer_registry["version"],
            "factor": "0.50",
        }
        cards = http.post("/sale-cards", create_body, expected=(200, 503))
        if isinstance(cards, dict) and cards.get("code") == "CUTTING_SERVICE_UNAVAILABLE":
            save(directory / "unconnected-sales-source.json", cards)
            result.update(status="blocked", positive_sales_source_adapter="not_connected")
            return
        assert isinstance(cards, list) and len(cards) == 5
        originals = {
            row["remnant_id"]: row
            for row in csv.DictReader(io.StringIO(files["stock_open.csv"].decode("utf-8-sig")))
        }
        materials = {
            row["material_id"]: row
            for row in csv.DictReader(io.StringIO(files["materials.csv"].decode("utf-8-sig")))
        }
        assert len({card["remnant_id"] for card in cards}) == 5
        price_checks = {}
        for card in cards:
            physical = http.get("/remnants/" + card["remnant_id"], params={"dataset_id": d})
            price_checks[card["card_id"]] = check_card(
                card, plan, originals, materials, buyers, proofs, physical, buyer_registry["version"]
            )
        save(directory / "five-working-cards.json", cards)
        save(directory / "independent-price-checks.json", price_checks)
        initial_csv_sha = working_csv(http, d, cards, directory / "working-initial.csv")
        sample = next(
            card
            for card in cards
            if materials[originals[card["remnant_id"]]["material_id"]]["закалённое"] != "1"
        )
        boundaries = []
        for factor in ("0.30", "0.70"):
            sample = http.call(
                "PATCH",
                "/sale-cards/" + sample["card_id"],
                {"dataset_id": d, "expected_version": sample["version"], "factor": factor},
            )
            assert sample["factor"] == factor
            cards = [sample if card["card_id"] == sample["card_id"] else card for card in cards]
            working_csv(http, d, cards, directory / f"working-factor-{factor}.csv")
            boundaries.append(independent_price(sample, originals[sample["remnant_id"]], materials))
        for factor in ("0.299999", "0.700001"):
            refused = http.call(
                "PATCH",
                "/sale-cards/" + sample["card_id"],
                {"dataset_id": d, "expected_version": sample["version"], "factor": factor},
                expected=(422,),
            )
            assert refused["code"] == "FACTOR_OUT_OF_RANGE", refused
            reread = http.get("/sale-cards", params={"dataset_id": d, "plan_id": plan["plan_id"]})
            assert next(card for card in reread if card["card_id"] == sample["card_id"]) == sample
            boundaries.append({"factor": factor, "status": "rejected_no_change", "response": refused})
        save(directory / "factor-boundaries.json", boundaries)
        piece = http.get("/remnants/" + sample["remnant_id"], params={"dataset_id": d})
        reserved = http.post(
            "/remnants/" + piece["remnant_id"] + "/reserve",
            {
                "dataset_id": d,
                "expected_version": piece["version"],
                "material_id": piece["material_id"],
                "dimensions": {"length_mm": 100, "width_mm": 100},
                "owner_context": "independent-new-reserve",
            },
        )
        assert reserved["remnant"]["active_reservation_id"]
        stale = http.get("/sale-cards", params={"dataset_id": d, "plan_id": plan["plan_id"]})
        stale_card = next(card for card in stale if card["card_id"] == sample["card_id"])
        assert stale_card["status"] == "stale" and stale_card["version"] > sample["version"]
        rechecked = http.post("/sale-cards/" + sample["card_id"] + "/recheck", params={"dataset_id": d})
        assert rechecked == stale_card
        refused = http.call(
            "PATCH",
            "/sale-cards/" + sample["card_id"],
            {"dataset_id": d, "expected_version": stale_card["version"], "factor": "0.50"},
            expected=(409,),
        )
        assert refused["code"] == "STALE_CARD"
        export_refusal = working_csv(http, d, stale, directory / "working-stale.csv", expected=409)
        assert export_refusal["code"] == "STALE_CARD"
        assert len({card["remnant_id"] for card in stale if card["status"] == "ready"}) == 4
        save(
            directory / "stale-working-cards.json",
            {
                "reserve": reserved,
                "cards": stale,
                "recheck": rechecked,
                "edit_rejected": refused,
                "export_rejected_without_partial_csv": export_refusal,
            },
        )
        schema = http.client.get("/openapi.json")
        schema.raise_for_status()
        paths = sorted(path for path in schema.json()["paths"] if "sale-cards" in path)
        save(
            directory / "working-export-adapter.json",
            {
                "status": "connected_real_positive_and_stale_negative",
                "public_card_paths": paths,
                "explanation": "POST /sale-cards/export returned the five exact working rows; "
                "after a real reserve it returned JSON409 with no CSV. Historical accepted ZIP checked separately.",
            },
        )
        assert "/api/v1/sale-cards/export" in paths
        historical_after = http.get("/runs/" + historical["run_id"] + "/accepted-result")
        assert historical_after == historical["delivery"]
        replay_zip = http.client.get(archive_url)
        replay_zip.raise_for_status()
        assert sha(replay_zip.content) == historical_zip_sha
        for filename, original in files.items():
            assert (directory / "inputs" / filename).read_bytes() == original
        result.update(
            status="PASS",
            acceptance_status="native_HTTP_targeted_T48_T49_U03_N01_not_human_or_full_release",
            positive_cards_adapter="connected",
            card_count=5,
            exact_distinct_buyers_per_card=3,
            decimal_price_boundaries="PASS",
            stale_on_real_reserve="PASS",
            stale_edit_blocked="PASS",
            working_CSV_export="PASS_current_snapshot_positive_and_stale409",
            working_initial_csv_sha256=initial_csv_sha,
            historical_accepted_zip="PASS_unchanged",
            historical_zip_sha256=historical_zip_sha,
            dataset_id=d,
            plan_id=plan["plan_id"],
            reserved_card_id=sample["card_id"],
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--expected-source-digest", required=True)
    parser.add_argument("--expected-exe-sha256", required=True)
    parser.add_argument("--expected-zip-sha256", required=True)
    parser.add_argument("--registry-csv", type=Path, required=True)
    parser.add_argument("--registry-evidence", type=Path, required=True)
    parser.add_argument("--expected-registry-csv-sha256", required=True)
    parser.add_argument("--expected-registry-evidence-sha256", required=True)
    parser.add_argument("--port", type=int, default=6900)
    parser.add_argument("--seconds", type=int, default=1)
    parser.add_argument("--budget", type=int, default=60)
    args = parser.parse_args()
    args.exe, args.output = args.exe.resolve(), args.output.resolve()
    assert not args.output.exists(), "Fresh private output required"
    assert 1 <= args.seconds <= 5 and args.budget >= 20
    exe_hash = sha(args.exe.read_bytes())
    archive_hash = sha(args.exe.parent.with_suffix(".zip").read_bytes())
    stamp = json.loads((args.exe.parent / "_internal/glassflow/build-info.json").read_text(encoding="utf-8"))
    assert exe_hash == args.expected_exe_sha256.lower()
    assert archive_hash == args.expected_zip_sha256.lower()
    assert stamp["commit"] == args.expected_commit and stamp["source_digest"] == args.expected_source_digest
    args.output.mkdir(parents=True)
    result = {
        "scope": "native_HTTP_developer_regression_not_human_not_closed_not_benchmark",
        "commit": stamp["commit"],
        "source_digest": stamp["source_digest"],
        "exe_sha256": exe_hash,
        "zip_sha256": archive_hash,
        "ai_profile": "local_limited",
        "status": "not_run",
    }
    save(args.output / "build-info.json", stamp)
    try:
        execute(args, result)
    except Exception as exc:
        result.update(status="FAIL", error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        result["exe_unchanged"] = sha(args.exe.read_bytes()) == exe_hash
        result["zip_unchanged"] = sha(args.exe.parent.with_suffix(".zip").read_bytes()) == archive_hash
        save(args.output / "report.json", result)
        print(result["status"], flush=True)


if __name__ == "__main__":
    main()
