"""CSV parser and reconstruction policy for the organisers' printed-order format."""

import csv
import io
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

from glassflow.contracts.document_orders import DocumentOrder, DocumentOrderLine
from glassflow.core.errors import AppError
from glassflow.modules.intelligence.catalog.text import normalize

HEADERS = (
    "order_no",
    "date",
    "manager",
    "customer",
    "line",
    "item",
    "height_mm",
    "width_mm",
    "pieces",
    "code",
    "qty",
    "unit",
    "price_tg",
    "sum_tg",
    "order_total_tg",
)
MAX_ROWS = 10000
MAX_BYTES = 8 * 1024 * 1024
CENT = Decimal("0.01")
_EDGE = re.compile(r"(?:обработка\s+(?:евро[- ]?)?кромки|евро[- ]?кромка)\s*[,·-]?\s*(?P<mm>\d+)\s*мм")
_CUTOUT = re.compile(r"тех(?:нический)?\.?\s+вырез")


def invalid(row, field, reason):
    return AppError(
        422,
        "DOCUMENT_CSV_INVALID",
        f"Строка {row}, поле {field}: {reason}",
        fields=[{"field": f"rows.{row}.{field}", "reason": reason}],
    )


def number(raw, field, row, *, optional=False, positive=False):
    text = raw[field].strip()
    if optional and not text:
        return None
    if not re.fullmatch(r"\d{1,12}(?:[.,]\d{1,8})?", text, re.ASCII):
        raise invalid(row, field, "Нужно конечное неотрицательное десятичное число.")
    val = Decimal(text.replace(",", "."))
    if positive and not val:
        raise invalid(row, field, "Значение должно быть положительным.")
    return val


def integer(raw, field, row):
    val = number(raw, field, row, positive=True)
    if val != val.to_integral_value():
        raise invalid(row, field, "Нужно положительное целое число.")
    return int(val)


@dataclass(frozen=True)
class Line:
    order_no: str
    date: str
    manager: str
    customer: str
    line: int
    item: str
    code: str
    unit: str
    pieces: int
    height: Decimal | None
    width: Decimal | None
    qty: Decimal
    price: Decimal
    amount: Decimal
    total: Decimal
    row: int


def parse_line(raw, row):
    for key in ("order_no", "date", "manager", "customer", "item", "code", "unit"):
        if not raw[key].strip() or len(raw[key]) > 512:
            raise invalid(row, key, "Нужна непустая строка длиной до 512 символов.")
    order_no = raw["order_no"].strip()
    if not re.fullmatch(r"[\w-][\w.-]{0,95}", order_no):
        raise invalid(row, "order_no", "Используйте до 96 букв, цифр, точек, дефисов или подчёркиваний.")
    try:
        day = date.fromisoformat(raw["date"].strip()).isoformat()
    except ValueError:
        raise invalid(row, "date", "Нужна календарная дата YYYY-MM-DD.") from None
    unit = normalize(raw["unit"]).rstrip(".")
    if unit not in {"м2", "шт", "усл"}:
        raise invalid(row, "unit", "Поддержаны м2, шт и усл.")
    height = number(raw, "height_mm", row, positive=True, optional=unit != "м2")
    width = number(raw, "width_mm", row, positive=True, optional=unit != "м2")
    return Line(
        order_no,
        day,
        raw["manager"].strip(),
        raw["customer"].strip(),
        integer(raw, "line", row),
        raw["item"].strip(),
        raw["code"].strip(),
        unit,
        integer(raw, "pieces", row),
        height,
        width,
        number(raw, "qty", row, positive=unit != "м2"),
        number(raw, "price_tg", row),
        number(raw, "sum_tg", row),
        number(raw, "order_total_tg", row),
        row,
    )


def parse(content):
    if len(content) > MAX_BYTES:
        raise AppError(413, "DOCUMENT_CSV_TOO_LARGE", "Размер CSV превышает 8 МиБ.")
    try:
        source = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise invalid(1 + content[: exc.start].count(b"\n"), "encoding", "Нужен CSV в UTF-8.") from None
    reader = csv.reader(io.StringIO(source, newline=""), strict=True)
    orders = defaultdict(dict)
    count = 0
    try:
        header = next(reader, [])
        if len(header) != len(HEADERS) or set(header) != set(HEADERS):
            raise invalid(1, "header", "Требуются 15 разных колонок: " + ", ".join(HEADERS))
        while True:
            row = reader.line_num + 1
            values = next(reader, None)
            if values is None:
                break
            if len(values) != len(header):
                raise invalid(row, "columns", "Число значений отличается от заголовка.")
            count += 1
            if count > MAX_ROWS:
                raise invalid(row, "line", f"В одном файле допускается до {MAX_ROWS} позиций.")
            line = parse_line(dict(zip(header, values, strict=True)), row)
            group = orders[line.order_no]
            if line.line in group:
                raise invalid(row, "line", f"В заказе {line.order_no} уже есть позиция {line.line}.")
            if group:
                first = next(iter(group.values()))
                for key in ("date", "manager", "customer"):
                    if getattr(first, key) != getattr(line, key):
                        raise invalid(
                            row, key, "Заголовок одного заказа должен быть одинаков во всех позициях."
                        )
            group[line.line] = line
    except csv.Error as exc:
        raise invalid(max(reader.line_num, 1), "csv", f"Нарушена структура CSV: {exc}") from None
    if not orders:
        raise invalid(2, "line", "В документе нет позиций.")
    return orders


def amount(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def output_number(value):
    return format(value, "f") if value is not None else None


def unit_price(line, kb_by_name, kind):
    products = kb_by_name.get(normalize(line.item), [])
    if len(products) == 1:
        item = products[0]
        rate = item.price(kind)
        if rate is not None and rate.amount is not None:
            return rate.amount, "kb", f"{item.product_id}:{rate.source_field}"
    return line.price, "document", f"row:{line.row}:price_tg"


def calculate_line(line, previous, kb, kb_by_name):
    warnings = []
    area = material_row = None
    perimeter = edge_rate = None
    price = qty = None
    source, ref = "unresolved", f"row:{line.row}"
    basis = "service"
    if line.unit == "м2":
        basis = "per_m2"
        area = amount(line.height * line.width / Decimal(1000000))
        qty = area * line.pieces
        price, source, ref = unit_price(line, kb_by_name, "per_m2")
    elif line.unit == "шт":
        basis, qty = "per_piece", Decimal(line.pieces)
        price, source, ref = unit_price(line, kb_by_name, "retail_unit")
    elif _CUTOUT.fullmatch(normalize(line.item)):
        qty, price, source, ref = (
            Decimal(line.pieces),
            Decimal(7000),
            "document_policy",
            "orders_docs:technical_cutout",
        )
    else:
        edge = _EDGE.fullmatch(normalize(line.item))
        if edge and previous is not None and previous.unit == "м2":
            thickness = int(edge["mm"])
            rate = kb.edge_rate(thickness) if thickness in {4, 6} else None
            material_row = previous.row
            material_mm = re.search(r"\b(\d+)\s*мм\b", normalize(previous.item))
            if rate and (not material_mm or int(material_mm[1]) == thickness):
                basis, qty = "perimeter_service", Decimal(1)
                perimeter = 2 * (previous.height + previous.width) / 1000
                edge_rate = rate.amount_per_m
                price = amount(perimeter * previous.pieces * edge_rate)
                source, ref = "kb_edge", f"{rate.rule_id}:{thickness}mm:{rate.amount_per_m}/m"
                if line.pieces != previous.pieces:
                    warnings.append("Число экземпляров услуги отличается от связанной позиции материала.")
            else:
                warnings.append(
                    "Толщина услуги не согласована с материалом или в прайсе отсутствует тариф кромки."
                )
        elif edge:
            warnings.append("Перед обработкой кромки отсутствует связанная позиция материала с размерами.")
        else:
            warnings.append("Для указанной услуги отсутствует правило расчёта печатного заказа.")
    computed = amount(qty * price) if qty is not None and price is not None else None
    for expected, declared, label in [
        (qty, line.qty, "Количество"),
        (price, line.price, "Цена"),
        (computed, line.amount, "Сумма позиции"),
    ]:
        if expected is not None and expected != declared:
            warnings.append(f"{label} в документе отличается от расчёта.")
    return DocumentOrderLine(
        line=line.line,
        item=line.item,
        code=line.code,
        unit=line.unit,
        pieces=line.pieces,
        height_mm=output_number(line.height),
        width_mm=output_number(line.width),
        declared_qty=output_number(line.qty),
        computed_qty=output_number(qty),
        area_per_piece_m2=output_number(area),
        declared_price_tg=output_number(line.price),
        computed_price_tg=output_number(price),
        declared_sum_tg=output_number(line.amount),
        computed_sum_tg=output_number(computed),
        declared_order_total_tg=output_number(line.total),
        price_source=source,
        evidence_ref=ref,
        price_basis=basis,
        source_row=line.row,
        material_source_row=material_row,
        perimeter_per_piece_m=output_number(perimeter),
        edge_rate_per_m_tg=output_number(edge_rate),
        warnings=warnings,
    )


def reconstruct(orders, kb, bundle_id, sha):
    kb_by_name = defaultdict(list)
    for product in kb.products:
        kb_by_name[normalize(product.name)].append(product)
    result = []
    with localcontext() as ctx:
        ctx.prec = 80
        for order_no, indexed in orders.items():
            rows = sorted(indexed.values(), key=lambda line: line.line)
            first = rows[0]
            lines = [
                calculate_line(line, rows[i - 1] if i else None, kb, kb_by_name)
                for i, line in enumerate(rows)
            ]
            warnings = [f"Позиция {line.line}. {message}" for line in lines for message in line.warnings]
            values = [line.computed_sum_tg for line in lines]
            total = sum(map(Decimal, values)) if all(v is not None for v in values) else None
            if any(line.total != first.total for line in rows):
                warnings.append("В строках заказа указаны разные итоги документа.")
            if sum(line.amount for line in rows) != first.total:
                warnings.append("Сумма напечатанных позиций отличается от итога документа.")
            if total is not None and total != first.total:
                warnings.append("Расчётный итог отличается от итога документа.")
            result.append(
                DocumentOrder(
                    order_no=order_no,
                    date=first.date,
                    manager=first.manager,
                    customer=first.customer,
                    line_count=len(rows),
                    declared_total_tg=output_number(first.total),
                    computed_total_tg=output_number(total),
                    review_required=bool(warnings),
                    bundle_id=bundle_id,
                    source_sha256=sha,
                    kb_version=kb.version,
                    lines=lines,
                    warnings=warnings,
                )
            )
    return result
