"""Reserve labels for future physical outputs without creating material or changing immutable cuts."""

from copy import deepcopy

from sqlalchemy import select

from glassflow.core.errors import AppError
from glassflow.core.models import ObjectRow
from glassflow.core.uow import canonical_hash

from .models import CutRemnant


def slots(data):
    for group in data.get("output_sets", []):
        for index, child in enumerate(group["children"]):
            key = canonical_hash([data["execution_ref"], group["remnant_id"], index])
            geometry = canonical_hash({"parent": group["remnant_id"], "output": {k: v for k, v in child.items() if k != "remnant_id"}})
            yield key, geometry, group["remnant_id"], index, child


def resolved_output_data(session, data):
    value = deepcopy(data)
    dataset_id = data["scope"]["dataset_id"]
    for key, geometry, _, _, child in slots(value):
        slot = session.get(ObjectRow, (dataset_id, "cut_output_identity_slot", key))
        if slot:
            if slot.data["geometry_sha256"] != geometry:
                raise AppError(409, "OUTPUT_METADATA_CHANGED", "Имена выходов не соответствуют неизменяемой физической геометрии.")
            child["remnant_id"] = slot.data["remnant_id"]
    return value


def check_output_names(session, data):
    dataset_id = data["scope"]["dataset_id"]
    seen = set()
    for key, _, _, _, child in slots(data):
        name = child.get("remnant_id")
        if name is None:
            continue  # The preparing write assigns a stable generated label before admitting cuts.
        if name in seen:
            raise AppError(422, "OUTPUT_ID_DUPLICATE", "Два физических выхода не могут иметь один номер.", conflicts=[name])
        seen.add(name)
        if session.scalar(select(CutRemnant.id).where(CutRemnant.dataset_id == dataset_id, CutRemnant.remnant_id == name)):
            raise AppError(409, "REMNANT_ID_EXISTS", "Такой номер уже принадлежит существующему материалу.", conflicts=[name])
        claim = session.get(ObjectRow, (dataset_id, "cut_output_identity", name))
        if claim and (claim.data.get("slot_ref") != key or claim.data.get("retired")):
            raise AppError(409, "OUTPUT_ID_RESERVED", "Номер уже выделен другому ожидаемому выходу.", conflicts=[name])


def reserve_output_identities(session, data, operator, note, replacements=None, expected_version=None):
    """Caller write transaction. Only identity metadata changes; stock/geometry/ledger do not."""
    from .service import CuttingService

    dataset_id, execution_ref = data["scope"]["dataset_id"], data["execution_ref"]
    batch = session.get(ObjectRow, (dataset_id, "cut_output_identity_batch", execution_ref))
    version = batch.version if batch else 0
    if expected_version is not None and expected_version != version:
        raise AppError(409, "VERSION_CONFLICT", "Список номеров выходов уже изменён.")
    if batch and replacements is None:
        value = resolved_output_data(session, data)
        check_output_names(session, value)
        return value, version
    replacement_map = {(r.parent_remnant_id, r.child_index): r.remnant_id for r in (replacements or [])}
    if len(replacement_map) != len(replacements or []):
        raise AppError(422, "OUTPUT_IDENTITY_DUPLICATE", "Повтор выхода в списке исправлений номеров.")
    known = {(parent, index) for _, _, parent, index, _ in slots(data)}
    if set(replacement_map) - known:
        raise AppError(422, "OUTPUT_IDENTITY_UNKNOWN", "Исправление относится к неизвестному физическому выходу.")
    service = CuttingService(session)
    changes = []
    names = set()
    for key, geometry, parent, index, child in slots(data):
        slot = session.get(ObjectRow, (dataset_id, "cut_output_identity_slot", key))
        if slot and slot.data["geometry_sha256"] != geometry:
            raise AppError(409, "OUTPUT_METADATA_CHANGED", "Коррекция номера не может изменять геометрию.")
        previous = slot.data["remnant_id"] if slot else child.get("remnant_id")
        name = replacement_map[(parent, index)] if (parent, index) in replacement_map else previous
        name = name or service._next_working_id(dataset_id)
        if name.upper() == "NEW" or name in names:
            raise AppError(422, "OUTPUT_ID_DUPLICATE", "Номера выходов должны быть различными и не NEW.", conflicts=[name])
        names.add(name)
        if session.scalar(select(CutRemnant.id).where(CutRemnant.dataset_id == dataset_id, CutRemnant.remnant_id == name)):
            raise AppError(409, "REMNANT_ID_EXISTS", "Номер уже занят существующим материалом.", conflicts=[name])
        claim = session.get(ObjectRow, (dataset_id, "cut_output_identity", name))
        if claim and (claim.data.get("slot_ref") != key or claim.data.get("retired")):
            raise AppError(409, "OUTPUT_ID_RESERVED", "Номер выделен другому ожидаемому выходу.", conflicts=[name])
        if claim is None:
            session.add(ObjectRow(dataset_id=dataset_id, kind="cut_output_identity", id=name, version=1,
                data={"execution_ref": execution_ref, "slot_ref": key, "retired": False}))
        if slot and previous != name:
            old_claim = session.get(ObjectRow, (dataset_id, "cut_output_identity", previous))
            if old_claim and old_claim.data.get("slot_ref") == key:
                old_claim.version += 1
                old_claim.data = {**old_claim.data, "retired": True}
        value = {"execution_ref": execution_ref, "parent_remnant_id": parent, "child_index": index,
            "remnant_id": name, "geometry_sha256": geometry, "operator": operator, "note": note}
        if slot is None:
            session.add(ObjectRow(dataset_id=dataset_id, kind="cut_output_identity_slot", id=key, version=1, data=value))
        elif slot.data["remnant_id"] != name:
            slot.version += 1
            slot.data = value
        changes.append({"parent_remnant_id": parent, "child_index": index, "before": previous, "after": name})
        session.flush()  # The next generated identity must see this pending claim, not only physical stock.
    if batch is None:
        batch = ObjectRow(dataset_id=dataset_id, kind="cut_output_identity_batch", id=execution_ref, version=0, data={})
        session.add(batch)
    batch.version, batch.data = version + 1, {"changes": changes, "operator": operator, "note": note}
    return resolved_output_data(session, data), batch.version
