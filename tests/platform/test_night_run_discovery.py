"""Read-only DB discovery; synthetic rows test scope, not full product acceptance."""

from glassflow.core.jobs import enqueue
from glassflow.core.models import ObjectRow
from glassflow.core.uow import write_transaction


def test_saved_runs_are_db_scoped_keep_older_accepted_and_recheck_bytes_on_open(client, imported):
    client.app.state.coordinator.stop()
    source_id = imported['dataset_id']
    copies = []
    for index in range(3):
        response = client.post(f'/api/v1/datasets/{source_id}/working-copy', json={'name': f'Discovery snapshot {index}'},
            headers={'Idempotency-Key': f'discovery-copy-{index}'})
        assert response.status_code == 200, response.text
        copies.append(response.json()['dataset_id'])
    first, second, unrelated = copies
    with write_transaction(client.app.state.session_factory) as session:
        for rid, did, owner, created, accepted in [
            ('older-accepted', first, source_id, '2026-11-29T00:01:00+00:00', 'pinned'),
            ('newer-partial', second, source_id, '2026-11-29T00:03:00+00:00', None),
            ('other-dataset-run', unrelated, unrelated, '2026-11-29T00:05:00+00:00', 'foreign'),
        ]:
            # The older snapshot intentionally lacks created_at: recover its DB job timestamp.
            data = dict(source_dataset_id=owner, modules=['crm', 'quality'] if rid == 'newer-partial' else ['crm'])
            if rid != 'older-accepted':
                data['created_at'] = created
            if accepted:
                data.update(accepted_export_id=accepted, accepted_files={})
            session.add(ObjectRow(dataset_id=did, kind='run', id=rid, version=0, data=data))
            job = enqueue(session, did, 'crm', {}, rid)
            job.created_at, job.state, job.result = created, 'completed', {'rows': []}
            if rid == 'newer-partial':
                failed = enqueue(session, did, 'quality', {}, rid)
                failed.state = 'failed'
    response = client.get(f'/api/v1/datasets/{source_id}/runs')
    assert response.status_code == 200, response.text
    assert response.json()['dataset_id'] == source_id
    rows = response.json()['runs']
    assert [r['run_id'] for r in rows] == ['newer-partial', 'older-accepted']
    assert rows[0]['status'] == 'partial' and rows[0]['accepted_export_id'] is None
    assert rows[1]['accepted_export_id'] == 'pinned'
    assert rows[1]['created_at'] == '2026-11-29T00:01:00+00:00'
    assert client.get(f'/api/v1/datasets/{first}/runs').json()['runs'] == [rows[1]]
    assert [r['run_id'] for r in client.get(f'/api/v1/datasets/{unrelated}/runs').json()['runs']] == ['other-dataset-run']
    assert client.get('/api/v1/datasets/missing-dataset/runs').status_code == 404
    # A discovered reference is not an integrity claim; opening still checks canonical bytes.
    opened = client.get('/api/v1/runs/older-accepted/accepted-result')
    assert opened.status_code == 409 and opened.json()['code'] == 'EXPORT_INTEGRITY'
