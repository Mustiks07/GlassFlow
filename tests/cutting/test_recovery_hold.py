"""Recovery holds preserve raw reservation/history while blocking further physical effects."""

from glassflow.core.models import DatasetRow, ObjectRow
from glassflow.modules.cutting.service import CuttingService
from glassflow.modules.cutting.uow import write_transaction

from .conftest import make_snapshot, register


def test_hold_blocks_reserve_consume_restore_but_preserves_owner_release(app_client):
    app, client = app_client
    register(app, "hold", make_snapshot([("held", "clear-4", 600, 400, False)], []))
    reserved = client.post("/api/v1/remnants/held/reserve", json={"dataset_id": "hold", "expected_version": 0,
        "owner_context": "owner", "material_id": "clear-4", "dimensions": {"length_mm": 100, "width_mm": 100}})
    assert reserved.status_code == 200
    reservation = reserved.json()["reservation"]
    with app.state.session_factory() as session:
        before = CuttingService(session).inventory_token("hold")
    with write_transaction(app.state.session_factory) as session:
        session.add(DatasetRow(id="hold", name="Synthetic hold", mode="workspace", fingerprint="hold",
                              source_hashes={}, row_counts={}))
        session.flush()
        session.add(ObjectRow(dataset_id="hold", kind="recovery_hold", id="held", version=1,
                              data={"active": True, "event_id": "damage", "reason": "Operator damage report"}))
    assert client.get("/api/v1/remnants/held", params={"dataset_id": "hold"}).json()["status"] == "withdrawn"
    with app.state.session_factory() as session:
        assert CuttingService(session).inventory_token("hold") != before
    blocked = client.post("/api/v1/remnants/held/consume", json={"dataset_id": "hold", "expected_version": 1,
                                                              "reservation_id": reservation["reservation_id"]})
    assert blocked.status_code == 409 and blocked.json()["code"] == "RECOVERY_HOLD"
    # Explicit release does not claim the piece is now physically available.
    release = client.post("/api/v1/remnants/held/release", json={"dataset_id": "hold", "expected_version": 1})
    assert release.status_code == 200 and release.json()["remnant"]["status"] == "withdrawn"
    reserve = client.post("/api/v1/remnants/held/reserve", json={"dataset_id": "hold", "expected_version": 2,
        "owner_context": "another-owner", "material_id": "clear-4", "dimensions": {"length_mm": 100, "width_mm": 100}})
    assert reserve.status_code == 409 and reserve.json()["code"] == "RECOVERY_HOLD"
    restore = client.post("/api/v1/remnants/held/restore", json={"dataset_id": "hold", "expected_version": 2})
    assert restore.status_code == 409 and restore.json()["code"] == "RECOVERY_HOLD"
