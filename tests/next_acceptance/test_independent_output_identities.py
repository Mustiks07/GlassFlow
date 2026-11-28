"""Independent pending-label races and immutable-geometry alias repair.

Legacy repair explicitly seeds an old immutable artifact; admission/progress/repair/consume
are real HTTP. That seeded history is not described as a fresh production API success.
"""

import importlib.util
import uuid
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path

from sqlalchemy import select

from glassflow.core.models import ObjectRow
from glassflow.core.uow import write_transaction
from glassflow.modules.cutting.models import CutRemnant

spec = importlib.util.spec_from_file_location("independent_identity_helpers", Path(__file__).with_name("test_independent_workflows.py"))
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
runtime = h.runtime
post = h.post
API = "/api/v1"


def unstarted(client, d, kb):
    sheet = h.ordered(client, d, kb, "NX-R73", 40, 30)
    body = dict(dataset_id=d, subject_type="order", subject_id=sheet["order_id"], expected_version=sheet["version"],
        execution_ref="new-identity-exam", execution_version=1, operator="exam-warehouse", note="Actual measured part geometry", discrepancy_reason="")
    template = post(client, "/cutting/execution-template", body)
    execution = post(client, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")})
    req = dict(dataset_id=d, execution_ref=execution["execution_ref"], execution_version=1, remnant_id="NX-R73",
        profile=dict(technology="guillotine_rectangular", equipment_ref="Independent explicitly entered equipment",
            kerf_mm=2, confirmed_by="exam-warehouse", note="Explicit synthetic 2mm kerf"))
    built = post(client, "/cutting/cut-program", req)
    assert built["program"]["status"] == "certified_sequence"
    leaf = max(built["replay"]["offcuts"].values(), key=lambda r: r["length_mm"] * r["width_mm"])
    child = dict(remnant_id="NX-pending-shared", dimensions={k: leaf[k] for k in ("length_mm", "width_mm")},
        x_mm=leaf["x_mm"], y_mm=leaf["y_mm"], location_raw="NX physical output")
    attachment = dict(dataset_id=d, expected_version=1, programs=[built["program"]],
        output_sets=[dict(remnant_id="NX-R73", children=[child])], operator="exam-warehouse", note="Actual outputs awaiting physical execution")
    return body, template, execution, built, attachment


def identity(client, d, ref, version, label, parent="NX-R73", index=0, key=None):
    return client.post(API + f"/cutting/executions/{ref}/output-identities", json=dict(dataset_id=d,
        expected_version=version, replacements=[dict(parent_remnant_id=parent, child_index=index, remnant_id=label)],
        operator="exam-label-operator", note="Label metadata correction only; no physical changes"),
        headers={"Idempotency-Key": key or uuid.uuid4().hex})


def test_pending_identity_race_alias_versions_scope_and_retired_claims(runtime):
    client, d, kb, _ = runtime
    body, template, source, built, attachment = unstarted(client, d, kb)
    other = post(client, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")})
    refs = [source["execution_ref"], other["execution_ref"]]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda ref: client.post(API + f"/cutting/executions/{ref}/production", json=attachment,
            headers={"Idempotency-Key": uuid.uuid4().hex}), refs))
    assert sorted(r.status_code for r in results) == [200, 409]
    denied = next(r for r in results if r.status_code == 409)
    assert denied.json()["code"] == "OUTPUT_ID_RESERVED"
    accepted = next(r.json() for r in results if r.status_code == 200)
    ref = accepted["execution_ref"]
    route = API + f"/cutting/executions/{ref}"
    before = client.get(route, params={"dataset_id": d}).json()
    version = before["summary"]["identity_version"]
    assert version == 1
    pending_collision = client.post(API + "/remnants", json=dict(dataset_id=d, material_id="clear-4",
        dimensions=dict(length_mm=100, width_mm=100), defect=False, remnant_id="NX-pending-shared", location_raw="Must not steal label"))
    assert pending_collision.status_code == 409 and pending_collision.json()["code"] == "OUTPUT_ID_RESERVED"
    progress = post(client, f"/cutting/executions/{ref}/progress", dict(dataset_id=d, expected_version=0,
        completed_operations={"NX-R73": 1}, operator="exam-warehouse", note="First immutable cut completed"))
    renamed = identity(client, d, ref, version, "NX-final-label", key="same-alias-key")
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["physical_inventory_changed"] is False
    assert identity(client, d, ref, version, "NX-final-label", key="same-alias-key").json() == renamed.json()
    after = client.get(route, params={"dataset_id": d}).json()
    for field in ("parts", "actual_plan", "programs", "scope", "remnants"):
        assert after[field] == before[field]
    old_child, new_child = deepcopy(before["output_sets"][0]["children"][0]), deepcopy(after["output_sets"][0]["children"][0])
    assert old_child.pop("remnant_id") == "NX-pending-shared"
    assert new_child.pop("remnant_id") == "NX-final-label"
    assert old_child == new_child
    assert after["summary"]["progress"]["completed_operations"] == progress["completed_operations"]
    assert identity(client, d, ref, version, "NX-stale-version").status_code == 409
    current_version = renamed.json()["identity_version"]
    assert identity(client, d, ref, current_version, "NX-R73").status_code == 409
    assert identity(client, d, ref, current_version, "NX-foreign-parent", parent="other-parent").status_code == 422
    assert identity(client, d, ref, current_version, "NX-foreign-slot", index=1).status_code == 422
    assert identity(client, d, ref, current_version, "NX-pending-shared").status_code == 409  # Retired claim cannot be reused.
    # Another dataset cannot reach this execution or claim its output by naming its ref.
    foreign = post(client, "/datasets/demo")
    foreign_id = post(client, f"/datasets/{foreign['dataset_id']}/working-copy", {})["dataset_id"]
    assert identity(client, foreign_id, ref, current_version, "NX-cross-dataset").status_code == 404
    physical = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    assert physical["status"] == "reserved"


def test_legacy_conflicting_identity_can_be_repaired_after_partial_without_changing_physics(runtime):
    client, d, kb, _ = runtime
    body, _, source, built, attachment = unstarted(client, d, kb)
    attached = post(client, f"/cutting/executions/{source['execution_ref']}/production", attachment)
    legacy_ref = "NX-explicit-legacy-fixture"
    # Seed only the pre-fix immutable evidence. No new physical material is inserted.
    with write_transaction(client.app.state.session_factory) as session:
        current = session.get(ObjectRow, (d, "cut_execution", attached["execution_ref"]))
        data = deepcopy(current.data)
        data["execution_ref"] = legacy_ref
        data["output_sets"][0]["children"][0]["remnant_id"] = "NX-R73"
        session.add(ObjectRow(dataset_id=d, kind="cut_execution", id=legacy_ref, version=1, data=data))
        session.add(ObjectRow(dataset_id=d, kind="cut_execution_progress", id=legacy_ref, version=1, data=dict(
            execution_ref=legacy_ref, execution_version=1, parent_remnant_ids=["NX-R73"], completed_operations={"NX-R73": 1},
            complete=False, operator="legacy operator", note="Explicit seeded historical partial progress")))
        immutable_before = deepcopy(data)
        stock_count = len(list(session.scalars(select(CutRemnant).where(CutRemnant.dataset_id == d))))
    before = client.get(API + f"/cutting/executions/{legacy_ref}", params={"dataset_id": d}).json()
    assert before["summary"]["identity_version"] == 0 and before["summary"]["state"] == "in_progress"
    repair = identity(client, d, legacy_ref, 0, "NX-repaired-legacy-label")
    assert repair.status_code == 200, repair.text
    with client.app.state.session_factory() as session:
        row = session.get(ObjectRow, (d, "cut_execution", legacy_ref))
        assert row.data == immutable_before  # The immutable execution JSON itself has not been rewritten.
        assert len(list(session.scalars(select(CutRemnant).where(CutRemnant.dataset_id == d)))) == stock_count
    after = client.get(API + f"/cutting/executions/{legacy_ref}", params={"dataset_id": d}).json()
    assert after["summary"]["progress"] == before["summary"]["progress"]
    for field in ("parts", "actual_plan", "programs", "scope"):
        assert after[field] == before[field]
    post(client, f"/cutting/executions/{legacy_ref}/progress", dict(dataset_id=d, expected_version=1,
        completed_operations={"NX-R73": len(built["program"]["operations"])}, operator="exam-warehouse", note="Remaining legacy cuts completed"))
    body |= dict(execution_ref=legacy_ref, execution_version=1)
    usage = post(client, "/material-use", body)
    assert post(client, "/material-use", body)["usage_id"] == usage["usage_id"]
    child = client.get(API + "/remnants/NX-repaired-legacy-label", params={"dataset_id": d}).json()
    assert child["status"] == "available" and child["parent_remnant_id"] == "NX-R73"
    assert identity(client, d, legacy_ref, repair.json()["identity_version"], "NX-after-consumption").status_code == 409
