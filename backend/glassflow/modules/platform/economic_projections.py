"""Immutable assumption-based economics using real, comparable cutting sources."""

from decimal import Decimal
from itertools import product

from glassflow.contracts.economics import (
    EconomicProjection,
    EconomicProjectionCreate,
    EconomicProjectionResult,
)
from glassflow.core.errors import AppError
from glassflow.core.models import ObjectRow, now, uid
from glassflow.core.uow import audit, canonical_hash, get_object
from glassflow.modules.platform import economics_wizard
from glassflow.modules.platform.economics import effect_components
from glassflow.modules.platform.imports import dataset


def results(body, first, final):
    a = body.assumptions
    before, after = Decimal(first), Decimal(final)
    saving = Decimal(body.assumed_saved_seconds or "0")
    costs = sum((Decimal(getattr(a, f)) for f in (
        "ai_monthly_tg", "hosting_monthly_tg", "support_monthly_tg")), Decimal(0))
    investment = Decimal(a.implementation_tg)
    _, material, labor, net, payback = effect_components(after, before,
        Decimal(a.monthly_dataset_multiplier), Decimal(a.material_use_fraction), saving,
        Decimal(a.monthly_operations), Decimal(a.hourly_rate_tg), costs, investment)
    ranges = []
    for field in ("monthly_operations", "monthly_dataset_multiplier", "hourly_rate_tg", "material_use_fraction"):
        interval = getattr(a.sensitivity, field)
        ranges.append((Decimal(interval.low), Decimal(interval.high)) if interval else (Decimal(getattr(a, field)),))
    values = [effect_components(after, before, multiplier, fraction, saving, operations, rate, costs, investment)[3]
              for operations, multiplier, rate, fraction in product(*ranges)]
    values = dict(final_material_value_tg=after, baseline_material_value_tg=before,
        material_delta_per_dataset_tg=after-before, monthly_material_effect_tg=material,
        labor_capacity_value_tg=labor if body.assumed_saved_seconds is not None else None,
        labor_status="assumption" if body.assumed_saved_seconds is not None else "not_included",
        monthly_costs_tg=costs, scenario_net_effect_tg=net, payback_months=payback,
        net_range_low_tg=min(values), net_range_high_tg=max(values))
    return EconomicProjectionResult(**{k: format(v.normalize(), "f") if isinstance(v, Decimal) else v
                                      for k, v in values.items()})


def create(session, body, services, data_dir, correlation):
    first, final = economics_wizard.comparable_sources(session, body, services, data_dir)
    owner = dataset(session, body.dataset_id)
    warnings = ["Сценарий с допущениями: не измеренная экономия и не прибыль компании.",
                "Оценка замещения материала не доказывает снижение закупок; продажи не включены.",
                "Чувствительность отражает заданные допущения, не доверительный интервал."]
    if body.assumed_saved_seconds is None:
        warnings.append("Экономия времени не включена: нет измерений или заданного основания.")
    else:
        warnings.append("Стоимость высвобождённого времени не означает сокращение денежных расходов на зарплату.")
    value = results(body, first.material_value_tg, final.material_value_tg)
    projection = EconomicProjection(**body.model_dump(), projection_id=uid(), created_at=now(),
        comparison_key=first.comparison_key, source_hashes=owner.source_hashes,
        input_hash=canonical_hash(body.model_dump(mode="json")),
        result_hash=canonical_hash(value.model_dump()), results=value, warnings=warnings)
    data = projection.model_dump(mode="json")
    session.add(ObjectRow(dataset_id=body.dataset_id, kind="economic_projection",
                          id=projection.projection_id, version=0, data=data))
    audit(session, body.dataset_id, "economics.projection", projection.projection_id, correlation, projection=data)
    return data


def verified_snapshot(data):
    value = EconomicProjection.model_validate(data.model_dump(mode="json") if hasattr(data, "model_dump") else data)
    body = value.model_dump(include=set(EconomicProjectionCreate.model_fields), mode="json")
    expected = results(value, value.results.baseline_material_value_tg, value.results.final_material_value_tg)
    if (canonical_hash(body) != value.input_hash or expected != value.results
            or canonical_hash(value.results.model_dump()) != value.result_hash):
        raise AppError(409, "PROJECTION_INTEGRITY", "Сохранённый сценарий не прошёл проверку целостности.")
    return value


def for_manifest(data, manifest, public_facts=None):
    """Scenario release is allowed separately; measured-release guards stay strict."""
    try:
        value = verified_snapshot(data)
    except AppError as exc:
        raise ValueError("Projection integrity failed") from exc
    final = manifest.get("module_provenance", {}).get("cutting", {})
    reference = f"plan:{manifest['dataset_id']}:{final.get('plan_id')}:{final.get('revision')}"
    if (value.final_ref != reference or any(value.source_hashes.get(k) != manifest["source_hashes"].get(k)
            for k in ("materials", "orders", "stock"))):
        raise ValueError("Projection is not bound to the accepted cutting plan and source inputs")
    if public_facts is not None and Decimal(value.results.final_material_value_tg) != Decimal(
            public_facts.cutting.replacement_value_tg):
        raise ValueError("Projection final material value differs from accepted solution")
    return value


def load(session, dataset_id, projection_id):
    return verified_snapshot(get_object(session, dataset_id, "economic_projection", projection_id).data)
