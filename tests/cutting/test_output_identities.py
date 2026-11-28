"""Real HTTP label allocation: no future-output collision can trap irreversible physical work."""

import importlib.util
import threading
from pathlib import Path

from glassflow.core.models import ObjectRow
from glassflow.core.uow import canonical_hash

spec = importlib.util.spec_from_file_location("output_identity_http_helpers",
    Path(__file__).resolve().parents[1] / "next_acceptance" / "test_independent_workflows.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
runtime = h.runtime
post = h.post
API = "/api/v1"


def prepare(client, d, kb, rid="NX-R73", child_id=None, attach=True):
    sheet = h.ordered(client, d, kb, rid)
    body = dict(dataset_id=d, subject_type="order", subject_id=sheet["order_id"], expected_version=sheet["version"],
        execution_ref="new", execution_version=1, operator="Synthetic identity operator", note="Actual output identity test")
    template = post(client, "/cutting/execution-template", body)
    recorded = post(client, "/cutting/executions", body | {k: template[k] for k in ("parts", "placements")})
    built = post(client, "/cutting/cut-program", dict(dataset_id=d, execution_ref=recorded["execution_ref"],
        execution_version=recorded["execution_version"], remnant_id=rid,
        profile=dict(technology="guillotine_rectangular", equipment_ref="Synthetic equipment", kerf_mm=2,
            confirmed_by="operator", note="Explicit engineering test kerf")))
    leaf = max(built["replay"]["offcuts"].values(), key=lambda r: r["length_mm"] * r["width_mm"])
    child = dict(remnant_id=child_id, dimensions={k: leaf[k] for k in ("length_mm", "width_mm")},
        x_mm=leaf["x_mm"], y_mm=leaf["y_mm"], location_raw="Synthetic output rack")
    attachment = dict(dataset_id=d, expected_version=1, programs=[built["program"]],
        output_sets=[dict(remnant_id=rid, children=[child])], operator="operator", note="Explicit actual outputs")
    if attach:
        derived = post(client, f"/cutting/executions/{recorded['execution_ref']}/production", attachment)
        body |= {k: derived[k] for k in ("execution_ref", "execution_version")}
    return body, recorded, attachment, built["program"]


def test_known_parent_conflict_rejected_and_generated_name_is_reserved_before_cut(runtime):
    client, d, kb, _ = runtime
    body, recorded, attachment, _ = prepare(client, d, kb, child_id="NX-R73", attach=False)
    failed = client.post(API + f"/cutting/executions/{recorded['execution_ref']}/production", json=attachment,
        headers={"Idempotency-Key": "known-id-conflict"})
    assert failed.status_code == 409 and failed.json()["code"] == "REMNANT_ID_EXISTS"
    attachment["output_sets"][0]["children"][0]["remnant_id"] = None
    derived = post(client, f"/cutting/executions/{recorded['execution_ref']}/production", attachment)
    history = client.get(API + f"/cutting/executions/{derived['execution_ref']}/production", params={"dataset_id": d}).json()
    name = history["output_sets"][0]["children"][0]["remnant_id"]
    assert name and history["identity_version"] == 1
    new_stock = dict(dataset_id=d, material_id="clear-4", dimensions=dict(length_mm=30, width_mm=30),
        defect=False, location_raw="Manual actual stock", remnant_id=name)
    rejected = client.post(API + "/remnants", json=new_stock)
    assert rejected.status_code == 409 and rejected.json()["code"] == "OUTPUT_ID_RESERVED"
    new_stock.pop("remnant_id")
    assert post(client, "/remnants", new_stock)["remnant_id"] != name
    assert client.get(API + f"/remnants/{name}", params={"dataset_id": d}).status_code == 404


def test_two_pending_executions_compete_for_custom_output_identity_before_cuts(runtime):
    client, d, kb, _ = runtime
    first = client.get(API + "/remnants/NX-R73", params={"dataset_id": d}).json()
    post(client, "/remnants", dict(dataset_id=d, material_id="clear-4", dimensions=first["dimensions"],
        defect=False, location_raw="Independent second physical parent", remnant_id="NX-R74"))
    prepared = [prepare(client, d, kb, rid=rid, child_id="shared-future-label", attach=False)
                for rid in ("NX-R73", "NX-R74")]
    barrier, responses = threading.Barrier(2), {}

    def attach(index):
        _, recorded, attachment, _ = prepared[index]
        barrier.wait()
        responses[index] = client.post(API + f"/cutting/executions/{recorded['execution_ref']}/production", json=attachment,
                                      headers={"Idempotency-Key": f"race-identity-{index}"})

    threads = [threading.Thread(target=attach, args=(i,)) for i in (0, 1)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(r.status_code for r in responses.values()) == [200, 409]
    loser = next(i for i in responses if responses[i].status_code == 409)
    assert responses[loser].json()["code"] == "OUTPUT_ID_RESERVED"
    prepared[loser][2]["output_sets"][0]["children"][0]["remnant_id"] = None
    replacements = post(client, f"/cutting/executions/{prepared[loser][1]['execution_ref']}/production", prepared[loser][2])
    labels = []
    for index, (body, _, _, _) in enumerate(prepared):
        derived = replacements if index == loser else responses[index].json()
        body |= {k: derived[k] for k in ("execution_ref", "execution_version")}
        history = client.get(API + f"/cutting/executions/{body['execution_ref']}/production", params={"dataset_id": d}).json()
        labels.append(history["output_sets"][0]["children"][0]["remnant_id"])
        post(client, "/material-use", body)
    assert len(set(labels)) == 2
    assert all(client.get(API + f"/remnants/{name}", params={"dataset_id": d}).json()["status"] == "available" for name in labels)


def test_identity_only_correction_after_partial_preserves_immutable_execution(runtime):
    client, d, kb, _ = runtime
    body, _, _, program = prepare(client, d, kb)
    before = client.get(API + f"/cutting/executions/{body['execution_ref']}/production", params={"dataset_id": d}).json()
    old_name = before["output_sets"][0]["children"][0]["remnant_id"]
    with client.app.state.session_factory() as session:
        original_hash = canonical_hash(session.get(ObjectRow, (d, "cut_execution", body["execution_ref"])).data)
    post(client, f"/cutting/executions/{body['execution_ref']}/progress", dict(dataset_id=d, expected_version=0,
        completed_operations={"NX-R73": 1}, operator="operator", note="First cut observed"))
    corrected = post(client, f"/cutting/executions/{body['execution_ref']}/output-identities", dict(dataset_id=d,
        expected_version=before["identity_version"], replacements=[dict(parent_remnant_id="NX-R73", child_index=0,
            remnant_id="corrected-output-label")], operator="operator", note="Only barcode label changes; cuts and dimensions immutable"))
    assert not corrected["physical_inventory_changed"] and corrected["identity_version"] == 2
    with client.app.state.session_factory() as session:
        assert original_hash == canonical_hash(session.get(ObjectRow, (d, "cut_execution", body["execution_ref"])).data)
    post(client, f"/cutting/executions/{body['execution_ref']}/progress", dict(dataset_id=d, expected_version=1,
        completed_operations={"NX-R73": len(program["operations"])}, operator="operator", note="Remaining actual cuts observed"))
    post(client, "/material-use", body)
    assert client.get(API + f"/remnants/{old_name}", params={"dataset_id": d}).status_code == 404
    assert client.get(API + "/remnants/corrected-output-label", params={"dataset_id": d}).json()["status"] == "available"


def test_progressed_execution_is_listed_before_newer_drafts_and_limit(runtime):
    client, d, kb, _ = runtime
    body, _, _, program = prepare(client, d, kb)
    detail = client.get(API + f"/cutting/executions/{body['execution_ref']}", params={"dataset_id": d}).json()
    # Ordinary alternative actual proposals, before any cuts, are legitimate.
    for _ in range(22):
        post(client, "/cutting/executions", body | dict(parts=detail["parts"], placements=detail["actual_plan"]["placements"]))
    post(client, f"/cutting/executions/{body['execution_ref']}/progress", dict(dataset_id=d, expected_version=0,
        completed_operations={program["remnant_id"]: 1}, operator="operator", note="Older actual execution started"))
    found = client.get(API + "/cutting/executions", params={"dataset_id": d, "subject_type": "order",
        "subject_id": body["subject_id"], "limit": 1}).json()
    assert len(found) == 1 and found[0]["execution_ref"] == body["execution_ref"] and found[0]["state"] == "in_progress"
