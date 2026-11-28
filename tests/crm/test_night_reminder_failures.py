import pytest

from glassflow.core.errors import AppError
from glassflow.core.models import ObjectRow


@pytest.mark.parametrize('status,code,expected_state', [
    (404, 'QUOTE_NOT_FOUND', 'stale'), (409, 'QUOTE_SOURCE_CHANGED', 'stale'),
    (503, 'SUBJECT_SERVICE_UNAVAILABLE', 'draft'), (409, 'UNEXPECTED_INVARIANT', 'draft'),
])
def test_expected_missing_objects_are_local_but_system_failures_remain_visible(client, imported, services, status, code, expected_state):
    class Resolver:
        failed = False

        def check(self, *args, **kwargs):
            if self.failed:
                raise AppError(status, code, 'Explicit injected resolver failure')
            return {'valid': True, 'version': 1}

    resolver = Resolver()
    services.subjects = resolver
    d = imported['dataset_id']
    response = client.post('/api/v1/crm/reminders', json=dict(dataset_id=d, recipient_client_id='C115',
        source_app_ids=['A0001'], owner='M1', subject_type='quote_example', subject_ref='synthetic', subject_version=1),
        headers={'Idempotency-Key': 'object-failure'})
    assert response.status_code == 200, response.text
    reminder = response.json()
    resolver.failed = True
    listing = client.get('/api/v1/crm/reminders', params={'dataset_id': d})
    assert listing.status_code == (200 if expected_state == 'stale' else status)
    with client.app.state.session_factory() as session:
        row = session.get(ObjectRow, (d, 'reminder', reminder['reminder_id']))
        assert row.data['state'] == expected_state
        assert row.version == (1 if expected_state == 'stale' else 0)
        if expected_state == 'stale':
            assert code in row.data['stale_reason']
