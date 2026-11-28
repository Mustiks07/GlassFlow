"""One-page assumption report. Does not synthesize or attest human measurements."""

from decimal import Decimal

from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle

from glassflow.modules.platform.reports import amount, footer, paragraph, styles


def build_projection(value, destination, font):
    if destination.exists():
        raise ValueError("Choose a new artifact path; existing materials are protected")
    s = styles(font)
    r, a = value.results, value.assumptions
    story = [paragraph("Экономика условного месяца", s["title"]),
             paragraph("СЦЕНАРИЙ / НЕ ИЗМЕРЕННЫЙ ЭФФЕКТ", s["heading"]),
             paragraph(value.name, s["subtitle"])]
    def money(v):
        return amount(Decimal(v)) if v is not None else "Не включено"
    rows = [("Оценка материала: итог / для сравнения", f"{money(r.final_material_value_tg)} / {money(r.baseline_material_value_tg)}"),
            ("Прирост оценки на один набор", money(r.material_delta_per_dataset_tg)),
            ("Материальный эффект / месяц", money(r.monthly_material_effect_tg)),
            ("Стоимость высвобождаемого времени / месяц", money(r.labor_capacity_value_tg)),
            ("Сервисы и поддержка / месяц", money(r.monthly_costs_tg)),
            ("Чистый сценарный эффект / месяц", money(r.scenario_net_effect_tg)),
            ("Разовое внедрение", money(a.implementation_tg)),
            ("Окупаемость, месяцев", money(r.payback_months) if r.payback_months is not None else "Нет при эффекте ≤ 0"),
            ("Чувствительность эффекта / месяц", f"{money(r.net_range_low_tg)} … {money(r.net_range_high_tg)}")]
    table = Table([[paragraph(label, s["body"]), paragraph(number, s["body"])] for label, number in rows],
                  colWidths=[108*mm, 66*mm])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.HexColor("#F3F7F8"), colors.white]),
        ("LEFTPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    story.append(table)
    notes = [f"Суммы в тенге. Материал: (итог − результат для сравнения) × множитель {a.monthly_dataset_multiplier} × доля {a.material_use_fraction}. {a.material_use_basis}"]
    if value.assumed_saved_seconds is None:
        notes.append("Время не включено: нет измерений/явного допущения. Ставка часа и число трудовых операций не используются.")
    else:
        notes.extend([f"Объём: {a.monthly_operations} операций/месяц. {a.monthly_volume_basis}",
            f"Ставка: {a.hourly_rate_tg} ₸/час. {a.hourly_rate_basis}",
            f"Допущение времени: {value.assumed_saved_seconds} секунд/операцию. {value.labor_assumption_basis}"])
    notes.extend([f"Расходы AI: {a.ai_monthly_tg}; хостинг: {a.hosting_monthly_tg}; поддержка: {a.support_monthly_tg}. {a.ai_cost_basis}",
        f"Внедрение: {a.implementation_basis}"])
    ranges = a.sensitivity.model_dump(exclude_none=True)
    if ranges:
        names = dict(monthly_operations="операции", monthly_dataset_multiplier="множитель набора",
                     hourly_rate_tg="ставка часа", material_use_fraction="доля использования")
        notes.append("Диапазоны допущений: " + "; ".join(
            f"{names[key]} {interval['low']}–{interval['high']}" for key, interval in ranges.items()))
    notes += value.warnings
    notes += [f"Для сравнения: {value.baseline_ref}; итог: {value.final_ref}.",
              f"Сценарий {value.projection_id}; входы SHA256 {value.input_hash}",
              f"Формула {value.formula_version}; результат SHA256 {value.result_hash}"]
    story.extend(paragraph(note, s["small"]) for note in notes)
    destination.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(destination), pagesize=A4, leftMargin=18*mm, rightMargin=18*mm,
                      topMargin=16*mm, bottomMargin=19*mm).build(story, onFirstPage=footer, onLaterPages=footer)
    if len(PdfReader(destination).pages) != 1:
        destination.unlink()
        raise ValueError("Projection must fit one readable page")
