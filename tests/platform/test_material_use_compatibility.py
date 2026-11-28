"""Stored pre-return receipts retain their signed JSON shape after additive DTO changes."""

from glassflow.contracts.material_use import MaterialUseRequest
from glassflow.core.models import MaterialUseRow
from glassflow.core.uow import canonical_hash, write_transaction


def test_legacy_request_transport_hash_stays_identical():
    legacy = dict(dataset_id="dataset", subject_type="order", subject_id="order", expected_version=3,
        execution_ref="execution", execution_version=1, operator="warehouse", note="", discrepancy_reason="")
    body = MaterialUseRequest.model_validate(legacy)
    assert body.idempotency_payload() == legacy
    assert canonical_hash(body.idempotency_payload()) == canonical_hash(legacy)
    returned = body.model_copy(update={"return_untouched_remnants": ["piece"], "untouched_return_confirmed": True})
    assert canonical_hash(returned.idempotency_payload()) != canonical_hash(legacy)


def test_legacy_receipt_hash_survives_actual_get_and_list(client, imported):
    dataset_id = imported["dataset_id"]
    receipt = dict(assessment=dict(scope=dict(dataset_id=dataset_id, subject_type="order", subject_id="legacy-order",
        subject_revision=1, facts_hash="legacy-facts", reservation_id="legacy-reservation", remnant_versions={"piece": 1}),
        execution_ref="legacy-execution", execution_version=1, planned_area_mm2=1200, actual_area_mm2=1200,
        planned_material_value_tg="12", actual_material_value_tg="12", validation_ref="legacy-validation",
        material_price_version="legacy-price"), confirmation_id="legacy-use", source_event_ref="legacy-event",
        reservation_state="consumed", post_remnant_versions={"piece": 2}, confirmed_at="2026-11-27T10:00:00Z")
    digest = canonical_hash(receipt)
    record = dict(dataset_id=dataset_id, usage_id="legacy-use", receipt=receipt, operator="warehouse", note="Legacy test evidence",
        discrepancy_reason="", created_at="2026-11-27T10:00:00Z", receipt_hash=digest)
    # Seed an old-format row, never update or bypass the immutable-ledger triggers.
    with write_transaction(client.app.state.session_factory) as session:
        session.add(MaterialUseRow(id="legacy-use", dataset_id=dataset_id, subject_type="order", subject_id="legacy-order",
            subject_revision=1, reservation_id="legacy-reservation", source_event_ref="legacy-event",
            execution_ref="legacy-execution", execution_version=1, intent_hash="legacy-intent", receipt_hash=digest,
            data=record, created_at=record["created_at"]))
    params = {"dataset_id": dataset_id}
    one = client.get("/api/v1/material-use/legacy-use", params=params)
    listing = client.get("/api/v1/material-use", params=params)
    assert one.status_code == listing.status_code == 200
    assert one.json() == listing.json()[0] == record
    assert canonical_hash(one.json()["receipt"]) == one.json()["receipt_hash"] == digest
