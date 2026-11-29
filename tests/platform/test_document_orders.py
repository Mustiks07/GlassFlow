import csv
import hashlib
import io
import json
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from glassflow.core.errors import AppError
from glassflow.core.models import AuditRow
from glassflow.modules.document_orders.reader import HEADERS, parse
from glassflow.modules.document_orders.router import router

PATH = "/api/v1/document-orders"


def document(rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=HEADERS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8-sig")


def part(**changes):
    row = dict(
        zip(
            HEADERS,
            [
                "00027",
                "2026-11-24",
                "M-X",
                "Учебный пример",
                "1",
                "Стекло 6 мм прозрачное",
                "455",
                "371",
                "3",
                "DEMO-81",
                "0.51",
                "м²",
                "8000",
                "4080.00",
                "6062.40",
            ],
            strict=True,
        )
    )
    return row | changes


def post_document(client, dataset_id, data, key=None):
    return client.post(
        PATH + "/import",
        data={"dataset_id": dataset_id},
        files={"file": ("образцы.csv", data, "text/csv")},
        headers={"Idempotency-Key": key} if key else {},
    )


@pytest.fixture
def workspace(client, imported):
    # This module can be exercised independently before the application composition is merged.
    if not any(getattr(route, "path", None) == PATH + "/import" for route in client.app.routes):
        client.app.include_router(router, prefix="/api/v1")
    response = client.post(
        f"/api/v1/datasets/{imported['dataset_id']}/working-copy",
        json={},
        headers={"Idempotency-Key": "document-tests-working-copy"},
    )
    assert response.status_code == 200, response.text
    return response.json()["dataset_id"]


def test_snapshot_lookup_byte_preservation_and_isolation(client, workspace, imported):
    # Area 0.168805 rounds per piece to 0.17; three pieces give 0.51 m².
    # Three perimeters use the actual millimetres: 2 × (.455+.371) × 3 × 400 = 1982.40.
    material = part(order_total_tg="6062.40")
    edge = part(
        line="2",
        item="Обработка кромки 6мм",
        unit="усл",
        height_mm="",
        width_mm="",
        code="EDGE-X",
        qty="1",
        price_tg="1982.4",
        sum_tg="1982.4",
        order_total_tg="6062.40",
    )
    second = part(
        order_no="200",
        line="7",
        item="Тех. вырез",
        height_mm="",
        width_mm="",
        unit="усл",
        pieces="2",
        qty="2",
        price_tg="7000",
        sum_tg="14000",
        order_total_tg="14000",
    )
    original = document([edge, second, material])
    assert post_document(client, imported["dataset_id"], original).status_code == 409
    initial = post_document(client, workspace, original, "idempotent-document")
    assert initial.status_code == 200, initial.text
    bundle = initial.json()
    assert bundle["order_count"] == 2 and bundle["line_count"] == 3
    assert bundle["source_sha256"] == hashlib.sha256(original).hexdigest() and bundle["warnings"] == []
    assert post_document(client, workspace, original, "idempotent-document").json() == bundle
    assert post_document(client, workspace, original, "second-key-for-same-upload").json() == bundle
    assert post_document(client, workspace, document([material]), "idempotent-document").status_code == 409
    scope = {"dataset_id": workspace, "bundle_id": bundle["bundle_id"]}
    assert client.get(PATH + "/bundles", params={"dataset_id": workspace}).json() == [bundle]
    orders = client.get(PATH, params=scope | {"search": "00"}).json()
    assert [entry["order_no"] for entry in orders] == ["00027", "200"]
    assert len(client.get(PATH, params=scope | {"search": "уЧеБнЫй"}).json()) == 2
    found = client.get(PATH + "/00027", params=scope).json()
    assert found["computed_total_tg"] == "6062.40" and not found["review_required"]
    first, second_line = found["lines"]
    assert (first["source_row"], second_line["source_row"], second_line["material_source_row"]) == (4, 2, 4)
    assert first["area_per_piece_m2"] == "0.17" and first["computed_qty"] == "0.51"
    assert first["price_source"] == "kb" and first["computed_sum_tg"] == "4080.00"
    assert second_line["computed_price_tg"] == "1982.40" and second_line["price_source"] == "kb_edge"
    assert second_line["perimeter_per_piece_m"] == "1.652" and second_line["edge_rate_per_m_tg"] == "400"
    assert client.get(PATH + "/00027/lines/1", params=scope).json() == first
    assert client.get(PATH + "/00027/lines/8", params=scope).status_code == 404
    assert client.get(PATH + "/27", params=scope).status_code == 404
    assert (
        client.get(PATH + "/00027", params=scope | {"dataset_id": imported["dataset_id"]}).status_code == 404
    )
    raw = client.get(f"{PATH}/bundles/{bundle['bundle_id']}/source", params={"dataset_id": workspace})
    assert raw.content == original and raw.headers["x-content-sha256"] == bundle["source_sha256"]
    with client.app.state.session_factory() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(AuditRow)
                .where(AuditRow.dataset_id == workspace, AuditRow.action == "document_orders.import")
            )
            == 1
        )


def test_material_quantity_can_round_to_zero_for_each_positive_piece(client, workspace):
    tiny = part(height_mm="41", width_mm="47", pieces="10", qty="0.00", sum_tg="0", order_total_tg="0")
    response = post_document(client, workspace, document([tiny]))
    assert response.status_code == 200, response.text
    scope = {"dataset_id": workspace, "bundle_id": response.json()["bundle_id"]}
    order = client.get(PATH + "/00027", params=scope).json()
    line = order["lines"][0]
    assert line["pieces"] == 10 and line["area_per_piece_m2"] == line["computed_qty"] == "0.00"
    assert order["computed_total_tg"] == "0.00" and not order["review_required"]


def test_changed_kb_preserves_original_snapshot_and_exposes_discrepancies(client, workspace, uploads):
    material = part(order_total_tg="4080")
    source = document([material])
    old = post_document(client, workspace, source).json()
    revised = json.loads(dict(uploads)["ksm_knowledge_base.json"])
    product = next(p for p in revised["товары"] if p["название"] == material["item"])
    product.update({"id": "new-demo-glass", "цена_за_м2_тг": 8311})
    changed = client.post(
        f"/api/v1/datasets/{workspace}/kb",
        data={"expected_version": "0"},
        files={"file": ("changed.json", json.dumps(revised, ensure_ascii=False).encode())},
        headers={"Idempotency-Key": "document-test-price-update"},
    )
    assert changed.status_code == 200, changed.text
    new = post_document(client, workspace, source).json()
    assert old["bundle_id"] != new["bundle_id"] and old["kb_version"] != new["kb_version"]
    ordered = client.get(PATH + "/bundles", params={"dataset_id": workspace}).json()
    assert [b["bundle_id"] for b in ordered] == [new["bundle_id"], old["bundle_id"]]

    def fetch(bundle):
        return client.get(
            PATH + "/00027", params={"dataset_id": workspace, "bundle_id": bundle["bundle_id"]}
        ).json()

    current, historic = fetch(new), fetch(old)
    assert historic["computed_total_tg"] == "4080.00" and not historic["review_required"]
    assert current["review_required"] and current["declared_total_tg"] == "4080"
    assert Decimal(current["computed_total_tg"]) == Decimal("0.51") * 8311
    assert current["lines"][0]["evidence_ref"].startswith("new-demo-glass:")


def test_unresolved_service_declared_quantity_and_document_rate(client, workspace):
    hardware = part(
        item="Фурнитура собственного образца",
        unit="шт",
        height_mm="",
        width_mm="",
        qty="4",
        pieces="3",
        price_tg="10.25",
        sum_tg="41",
        order_total_tg="71",
    )
    orphan = part(
        line="2",
        item="Обработка кромки 4мм",
        unit="усл",
        height_mm="",
        width_mm="",
        pieces="1",
        qty="1",
        price_tg="30",
        sum_tg="30",
        order_total_tg="71",
    )
    result = post_document(client, workspace, document([hardware, orphan]))
    assert result.status_code == 200, result.text
    scope = {"bundle_id": result.json()["bundle_id"], "dataset_id": workspace}
    order = client.get(PATH + "/00027", params=scope).json()
    assert order["review_required"] and order["computed_total_tg"] is None
    piece, edge = order["lines"]
    assert piece["computed_sum_tg"] == "30.75" and piece["computed_qty"] == "3"
    assert piece["declared_qty"] == "4" and piece["price_source"] == "document" and piece["warnings"]
    assert edge["computed_sum_tg"] is None and edge["warnings"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("unit", "кг"),
        ("price_tg", "NaN"),
        ("qty", "-1"),
        ("height_mm", "Infinity"),
        ("width_mm", "0"),
        ("pieces", "1.2"),
        ("order_no", "../unsafe"),
        ("date", "2026-02-30"),
    ],
)
def test_invalid_document_values_identify_source_field(field, value):
    with pytest.raises(AppError) as error:
        parse(document([part(), part(line="2") | {field: value}]))
    assert error.value.status == 422 and error.value.fields[0]["field"] == f"rows.3.{field}"


def test_malformed_input_never_creates_a_partial_snapshot(client, workspace):
    for raw, field in [
        (document([part(), part()]), "rows.3.line"),
        (document([part(), part(line="2", manager="другая запись")]), "rows.3.manager"),
        (b"order_no,item\n27,Sku\n", "rows.1.header"),
        (b"\xff\xfe", "rows.1.encoding"),
    ]:
        response = post_document(client, workspace, raw)
        assert response.status_code == 422 and response.json()["field_errors"][0]["field"] == field
    assert client.get(PATH + "/bundles", params={"dataset_id": workspace}).json() == []
