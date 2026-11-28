"""Read-only independent CSV geometry/metrics and PDF evidence audit. No solver/API."""

import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    return list(csv.DictReader(io.StringIO(path.read_bytes().decode("utf-8"))))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    directory = root / "docs/release/next-stage/runtime-92beb00/final-series"
    series = read(directory / "series.json")
    stamp = read(root / "dist/GlassFlow/_internal/glassflow/build-info.json")
    errors = []

    def require(test, message):
        if not test:
            errors.append(message)

    require(series["runtime"] == stamp, "Series runtime stamp differs from exact native build")
    require(stamp["commit"] == "92beb00ba8f7848c9a6cf95f6d22285eaa8c1098", "Wrong runtime")
    require(series["transport"] == "actual_frozen_windows_tcp", "Unexpected transport")
    source_paths = {}
    for name, digest in series["input_hashes"].items():
        candidates = list((root / "inputs").rglob(name))
        require(len(candidates) == 1, f"Ambiguous source {name}")
        path = candidates[0]
        require(sha(path.read_bytes()) == digest, f"Source bytes differ: {name}")
        source_paths[name] = path
    materials = {r["material_id"]: r for r in rows(source_paths["materials.csv"])}
    stock = {r["remnant_id"]: r for r in rows(source_paths["stock_open.csv"])}
    orders = {r["part_id"]: r for r in rows(source_paths["orders_open.csv"])}
    order_ids = defaultdict(set)
    for pid, part in orders.items():
        order_ids[part["order_id"]].add(pid)
    headers = {
        "solution.csv": ["part_id", "remnant_id", "x_mm", "y_mm", "rot"],
        "answers.csv": ["id", "answer"],
        "picks.csv": ["app_id"],
        "verdicts.csv": ["id", "verdict", "correct"],
        "sale_cards.csv": ["remnant_id", "title", "price_tg", "description", "target_buyer", "top3_buyers"],
        "buyers_top50.csv": ["name", "city", "category", "url", "why", "source_url", "score"],
    }
    audited = {}
    for mode in ("baseline", "selected"):
        run = series[mode]
        manifest = run["manifest"]
        downloaded = directory / mode / "downloaded"
        require(manifest == read(downloaded / "manifest.json"), f"{mode} manifest snapshot differs")
        require(manifest["source_hashes"] == series["source"]["source_hashes"], f"{mode} different inputs")
        require(manifest["run_id"] == run["run_id"], f"{mode} run binding")
        require(manifest["dataset_id"] == run["dataset_id"], f"{mode} dataset binding")
        require(manifest["build_info"] == stamp, f"{mode} build binding")
        checked_files, tables = {}, {}
        for name, metadata in run["files"].items():
            data = (downloaded / name).read_bytes()
            require(sha(data) == metadata["sha256"], f"{mode} downloaded hash {name}")
            require(len(data) == metadata["bytes"], f"{mode} downloaded byte count {name}")
            if name in headers:
                reader = csv.DictReader(io.StringIO(data.decode("utf-8")))
                table = list(reader)
                require(reader.fieldnames == headers[name], f"{mode} exact CSV header {name}")
                require(not data.startswith(b"\xef\xbb\xbf"), f"{mode} CSV BOM {name}")
                require(len(table) == metadata["rows"], f"{mode} row count {name}")
                require(sha(data) == manifest["files"][name], f"{mode} accepted manifest file {name}")
                require(all(None not in row for row in table), f"{mode} CSV extra cells {name}")
                tables[name] = table
            checked_files[name] = dict(sha256=sha(data), bytes=len(data))
        solution = tables["solution.csv"]
        require(len(solution) == len(orders), f"{mode} all orders represented")
        require({r["part_id"] for r in solution} == set(orders), f"{mode} exact part IDs")
        require(len({r["part_id"] for r in solution}) == len(solution), f"{mode} duplicate part")
        placed = defaultdict(list)
        covered = set()
        area, value = 0, Decimal(0)
        for row in solution:
            pid, rid = row["part_id"], row["remnant_id"]
            if rid == "NEW":
                continue
            require(rid in stock, f"{mode} unknown original remnant {rid}")
            part, remnant = orders[pid], stock[rid]
            require(part["material_id"] == remnant["material_id"], f"{mode} material mismatch {pid}")
            require(not (part["премиум"] == "1" and remnant["дефект"] == "1"), f"{mode} premium defect {pid}")
            pw, ph = int(part["длина_мм"]), int(part["ширина_мм"])
            sw, sh = int(remnant["длина_мм"]), int(remnant["ширина_мм"])
            x, y, rot = (int(row[name]) for name in ("x_mm", "y_mm", "rot"))
            require(rot in (0, 1), f"{mode} invalid rotation {pid}")
            w, h = (ph, pw) if rot else (pw, ph)
            material = materials[part["material_id"]]
            if material["закалённое"] == "1":
                require((abs(pw-sw) <= 2 and abs(ph-sh) <= 2) or (abs(ph-sw) <= 2 and abs(pw-sh) <= 2), f"{mode} tempered size {pid}")
                require(not placed[rid], f"{mode} tempered reuse {rid}")
            else:
                require(x >= 5 and y >= 5 and x+w <= sw-5 and y+h <= sh-5, f"{mode} edge margin {pid}")
                for old_pid, ox, oy, ow, oh in placed[rid]:
                    separate = x+w+3 <= ox or ox+ow+3 <= x or y+h+3 <= oy or oy+oh+3 <= y
                    require(separate, f"{mode} overlap/gap {pid}/{old_pid}")
            placed[rid].append((pid, x, y, w, h))
            covered.add(pid)
            area += pw*ph
            value += Decimal(pw*ph) / Decimal(1_000_000) * Decimal(material["цена_нового_стекла_тг_за_м2"])
        total_area = sum(int(r["длина_мм"])*int(r["ширина_мм"]) for r in orders.values())
        free = set(stock)-set(placed)
        counts = dict(covered_area_mm2=area, total_area_mm2=total_area,
                      covered_parts=len(covered), total_parts=len(orders),
                      fully_covered_orders=sum(ids <= covered for ids in order_ids.values()),
                      total_orders=len(order_ids), free_original_remnants=len(free),
                      used_original_remnants=len(placed))
        result = run["accepted_cutting"]["result"]
        for key, val in counts.items():
            require(result["metrics"][key] == val, f"{mode} metric mismatch {key}")
        coverage = (Decimal(area)*100/Decimal(total_area)).quantize(Decimal("0.0000001"))
        require(str(coverage) == result["metrics"]["coverage_percent"], f"{mode} coverage percent")
        require(value == Decimal(result["metrics"]["replacement_value_tg"]), f"{mode} exact material valuation")
        require(set(result["free_original_remnant_ids"]) == free, f"{mode} free inventory IDs")
        buyers = tables["buyers_top50.csv"]
        names = {buyer["name"] for buyer in buyers}
        require(len(buyers) == len(names) == 50, f"{mode} fifty unique buyer names")
        cards = tables["sale_cards.csv"]
        require(len(cards) == len({r["remnant_id"] for r in cards}) == 5, f"{mode} five distinct cards")
        card_evidence = []
        for card in cards:
            rid = card["remnant_id"]
            require(rid in free, f"{mode} card is not a free original piece {rid}")
            top = [name.strip() for name in card["top3_buyers"].split(";")]
            require(len(top) == len(set(top)) == 3 and set(top) <= names, f"{mode} exact three registry buyers {rid}")
            require(card["target_buyer"] == top[0], f"{mode} first target buyer {rid}")
            require(Decimal(card["price_tg"]) > 0, f"{mode} positive quoted card price {rid}")
            card_evidence.append(dict(remnant_id=rid, buyers=top, original_stock=stock[rid]))
        for output, source, id_field in (("answers.csv", "questions_open.csv", "id"), ("verdicts.csv", "dialogs_open.csv", "id")):
            actual = [r[id_field] for r in tables[output]]
            expected = {r[id_field] for r in rows(source_paths[source])}
            require(len(actual) == len(set(actual)) and set(actual) == expected, f"{mode} {output} exact IDs")
        picks = [r["app_id"] for r in tables["picks.csv"]]
        require(len(picks) == len(set(picks)) == 25, f"{mode} 25 unique CRM picks")
        require(set(picks) <= {r["app_id"] for r in rows(source_paths["applications_open.csv"])}, f"{mode} picks source membership")
        require(run["validator"]["exit_code"] == 0, f"{mode} recorded official validator failure")
        require(sha(source_paths["stock_open.csv"].parent.joinpath("validate.py").read_bytes()) == run["validator"]["sha256"], f"{mode} validator bytes")
        audited[mode] = dict(run_id=run["run_id"], dataset_id=run["dataset_id"], config=run["config"],
                             observer_seconds=run["elapsed_seconds"], engine_wall_seconds=result["evidence"].get("wall_seconds"),
                             solver_elapsed_seconds=result["evidence"].get("elapsed_seconds"),
                             coverage_percent=str(coverage), replacement_value_tg=str(value), counts=counts,
                             search_status=result["search_status"], files=checked_files, cards=card_evidence)
    delta = Decimal(audited["selected"]["replacement_value_tg"])-Decimal(audited["baseline"]["replacement_value_tg"])
    evidence = read(directory / "reports/report-evidence.json")
    build = read(directory / "reports/report-build.json")
    require(sha((directory / "reports/report-evidence.json").read_bytes()) == build["evidence_sha256"], "PDF source evidence hash")
    projection = evidence["economic_projection"]
    expected_economics = dict(material_delta_per_dataset_tg=delta, monthly_material_effect_tg=delta/2,
                              scenario_net_effect_tg=delta/2-5000, net_range_low_tg=Decimal(-5000),
                              net_range_high_tg=delta*4-5000,
                              payback_months=Decimal(50000)/(delta/2-5000))
    for key, val in expected_economics.items():
        require(Decimal(projection["results"][key]) == val, f"Conditional economics {key}")
    require(projection["results"]["labor_capacity_value_tg"] is None, "Labor fabricated")
    require(projection["results"]["confirmed_cash_savings_tg"] is None, "Confirmed cash fabricated")
    require(projection["measured_release_eligible"] is False, "Scenario mislabelled as measured release")
    examples = read(directory / "examples-evidence.json")
    require(examples["manifest"] == series["selected"]["manifest"], "Example manifest binding")
    accepted_solution = {r["part_id"]: r for r in rows(directory / "selected/downloaded/solution.csv")}
    answers = {r["id"]: r for r in rows(directory / "selected/downloaded/answers.csv")}
    verdicts = {r["id"]: r for r in rows(directory / "selected/downloaded/verdicts.csv")}
    for kind, items in examples["examples"].items():
        require(len(items) == 3, f"Three real examples: {kind}")
        for item in items:
            require(item["run_id"] == series["selected"]["run_id"], f"{kind} example source run")
            if kind == "cutting":
                require(item["dataset_id"] == series["selected"]["dataset_id"], "Cut example dataset")
                remnant = stock[item["remnant_id"]]
                require((item["length_mm"], item["width_mm"]) == (int(remnant["длина_мм"]), int(remnant["ширина_мм"])), "Cut example stock size")
                for placement in item["placements"]:
                    source = accepted_solution[placement["part_id"]]
                    require(source["remnant_id"] == item["remnant_id"], "Cut example assignment")
                    require(all(placement[k] == int(source[k]) for k in ("x_mm", "y_mm", "rot")), "Cut example coordinates")
            elif kind in ("answers", "quality"):
                source_id = item["source_ref"].split("#")[1].split(";")[0]
                table = answers if kind == "answers" else verdicts
                keys = ("answer",) if kind == "answers" else ("verdict", "correct")
                require(all(item[k] == table[source_id][k] for k in keys), f"{kind} example differs from actual CSV")
            elif kind == "reminders":
                require(item["state"] == "draft", "Reminder example not a local draft")
                require(f"source-run:{series['selected']['run_id']}" in item["source_ref"], "Reminder explicit cross-dataset source")
    pdfs = {}
    for name, digest in build["files"].items():
        data = (directory / "reports" / name).read_bytes()
        require(sha(data) == digest, f"PDF bytes {name}")
        pdfs[name] = sha(data)
    report = dict(status="passed" if not errors else "failed", errors=errors,
                  review_kind="read_only_solver_free_artifact_recalculation", source_commit=stamp["commit"],
                  series_sha256=sha((directory / "series.json").read_bytes()),
                  input_hashes=series["input_hashes"], runs=audited, replacement_value_delta_tg=str(delta),
                  conditional_economics={k: str(v) for k, v in expected_economics.items()}, pdf_hashes=pdfs,
                  limits=["Does not rerun native, browser, solver, provider or human measurement.",
                          "Registry membership is checked; actual buyer demand and contact are not proved.",
                          "Open organizer inputs, not hidden competition accuracy or global optimization proof.",
                          "Material replacement valuation and conditional scenario, not profit or actual cash savings.",
                          "New coverage is lower than historical 59.1766821%; different runs must stay distinct."])
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(dict(status=report["status"], errors=errors,
                          coverage={k: v["coverage_percent"] for k, v in audited.items()},
                          replacement_value_delta_tg=str(delta)), ensure_ascii=False))
    raise SystemExit(bool(errors))


if __name__ == "__main__":
    main()
