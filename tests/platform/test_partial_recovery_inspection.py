"""A post-cut observation is durable; only a verified false alarm is retractable."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("partial_recovery_exam",
    Path(__file__).resolve().parents[1] / "next_acceptance/test_independent_scenarios_production.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
runtime = h.runtime


def test_partial_observation_hold_reinspection_and_immutable_resume(runtime):
    client, dataset_id, kb, _ = runtime
    _, _, usage, _, built = h.prepared_production(client, dataset_id, kb)
    route = f"/cutting/executions/{usage['execution_ref']}/progress"
    progress = h.post(client, route, dict(dataset_id=dataset_id, expected_version=0,
        completed_operations={"NX-R73": 1}, operator="warehouse", note="One physical cut confirmed"))
    piece = client.get(h.API + "/remnants/NX-R73", params={"dataset_id": dataset_id}).json()
    event = h.post(client, "/recovery/events", dict(dataset_id=dataset_id, event_kind="measurement",
        remnant_id="NX-R73", expected_remnant_version=piece["version"],
        dimensions=dict(length_mm=30, width_mm=20), operator="warehouse",
        note="Possible measurement discrepancy after first cut", human_confirmed=True))
    assert event["physical_reconciliation_required"] and event["hold_active"]
    assert not event["domain_change_applied"]
    held = client.get(h.API + "/recovery/events/" + event["event_id"], params={"dataset_id": dataset_id}).json()
    assert held["dimensions"] == dict(length_mm=30, width_mm=20)
    body = dict(dataset_id=dataset_id, expected_version=event["version"],
        expected_remnant_version=piece["version"], operator="warehouse", human_confirmed=True,
        note="Physical reinspection of parent and started program", observation_retracted=True,
        confirmed_dimensions=piece["dimensions"], confirmed_defect=piece["defect"])
    h.post(client, "/recovery/events/" + event["event_id"] + "/resolve-hold",
        {k: v for k, v in body.items() if k not in {"observation_retracted", "confirmed_dimensions", "confirmed_defect"}}, status=409)
    failed = h.post(client, "/recovery/events/" + event["event_id"] + "/inspect-retract",
        body | {"confirmed_dimensions": event["dimensions"]}, status=409)
    assert failed["code"] == "INSPECTION_GEOMETRY_CHANGED"
    current = client.get(h.API + "/remnants/NX-R73", params={"dataset_id": dataset_id}).json()
    assert current["dimensions"] == piece["dimensions"]
    resolved = h.post(client, "/recovery/events/" + event["event_id"] + "/inspect-retract", body)
    assert resolved["observation_retracted"] and not resolved["hold_active"]
    assert resolved["dimensions"] == event["dimensions"]  # Keep the original observation as evidence.
    saved = client.get(h.API + f"/cutting/executions/{usage['execution_ref']}/production",
        params={"dataset_id": dataset_id}).json()
    assert saved["progress"]["completed_operations"] == {"NX-R73": 1}
    h.post(client, route, dict(dataset_id=dataset_id, expected_version=progress["version"],
        completed_operations={"NX-R73": len(built["program"]["operations"])},
        operator="warehouse", note="Remaining cuts physically confirmed after reinspection"))
    assert h.post(client, "/material-use", usage)["receipt"]["reservation_state"] == "consumed"
