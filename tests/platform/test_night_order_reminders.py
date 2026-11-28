"""Production HTTP regressions for independent alternatives and reminder isolation."""

import csv
import io
import json
from pathlib import Path

import pytest
from conftest import import_dataset
from fastapi.testclient import TestClient
from integration.test_runtime import action, complete_use, order, post, quote

from glassflow.main import create_app


@pytest.fixture
def production(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        client.get('/api/v1/session')
        source = post(client, '/datasets/demo')
        workspace = post(client, f"/datasets/{source['dataset_id']}/working-copy", {})
        yield client, workspace['dataset_id']


def test_alternative_reservation_preserves_original_commitment_through_actual_use(production):
    client, d = production
    q, _ = quote(client, d)
    rid = q['candidate_refs'][0]['remnant_id']
    sheet = action(client, action(client, order(client, d, q, rid), 'confirm'), 'reserve')
    reservation_id = sheet['reservation']['reservation_id']
    alternative = sheet['facts']['alternative_remnant_ids'][0]
    other = client.get(f'/api/v1/remnants/{alternative}', params={'dataset_id': d}).json()
    post(client, f'/remnants/{alternative}/reserve', dict(dataset_id=d,
        expected_version=other['version'], owner_context='second-manager', material_id=q['material_id'],
        dimensions=sheet['facts']['requested_dimensions']))
    queue = client.get('/api/v1/workflow/queue', params={'dataset_id': d})
    assert queue.status_code == 200, queue.text
    own_item = next(row for row in queue.json()['items'] if row['subject_id'] == sheet['order_id'])
    assert own_item['reason_code'] == 'WAREHOUSE_CHECK_REQUIRED'
    issued = post(client, '/warehouse-documents', dict(dataset_id=d, subject_type='order',
        subject_id=sheet['order_id'], expected_version=sheet['version'], operator='manager'))
    assert issued['snapshot']['reservation']['reservation_id'] == reservation_id
    for operation in ('warehouse-check', 'handover'):
        sheet = action(client, sheet, operation)
        assert sheet['reservation']['reservation_id'] == reservation_id
        assert sheet['quote_state'] == 'confirmed'
    receipt = complete_use(client, sheet, 'order')['receipt']
    assert receipt['reservation_state'] == 'consumed'


def test_quote_conflict_invalidates_one_reminder_once_and_does_not_hide_queue(production):
    client, d = production
    q, _ = quote(client, d)
    recipient = post(client, '/crm/rank', {'dataset_id': d})['rows'][0]
    base = dict(dataset_id=d, recipient_client_id=recipient['client_id'],
        source_app_ids=[recipient['app_id']], owner='M2', due_at='2027-01-01T10:00:00Z')
    stale = post(client, '/crm/reminders', base | dict(subject_type='quote_example',
        subject_ref=q['quote_id'], subject_version=q['revision']))
    good = post(client, '/crm/reminders', base | dict(subject_type='interest', subject_ref='Стекло'))
    kb = json.loads((Path(__file__).parents[2] / 'inputs/PACK_for_teams/2_assistant_crm/ksm_knowledge_base.json').read_text(encoding='utf8'))
    next(p for p in kb['товары'] if p['id'] == 'steklo-6-prozrachnoe')['цена_за_м2_тг'] = 8100
    change = client.post(f'/api/v1/datasets/{d}/kb', data={'expected_version': '0'},
        files={'file': ('kb.json', json.dumps(kb, ensure_ascii=False).encode(), 'application/json')},
        headers={'Idempotency-Key': 'new-price'})
    assert change.status_code == 200, change.text
    listing = client.get('/api/v1/crm/reminders', params={'dataset_id': d})
    assert listing.status_code == 200, listing.text
    rows = {r['reminder_id']: r for r in listing.json()}
    changed = rows[stale['reminder_id']]
    assert changed['state'] == 'stale' and 'QUOTE_SOURCE_CHANGED' in changed['stale_reason']
    assert rows[good['reminder_id']]['state'] == 'draft'
    assert client.get('/api/v1/crm/reminders', params={'dataset_id': d}).json() == listing.json()
    assert client.get(f"/api/v1/crm/reminders/{stale['reminder_id']}", params={'dataset_id': d}).json() == changed
    assert post(client, f"/crm/reminders/{good['reminder_id']}/confirm",
        dict(dataset_id=d, expected_version=good['version']))['state'] == 'scheduled'
    assert post(client, f"/crm/reminders/{stale['reminder_id']}/cancel",
        dict(dataset_id=d, expected_version=changed['version']))['state'] == 'cancelled'


def test_subject_recommendations_cite_matching_history_without_changing_contest_picks(production):
    client, d = production
    before = post(client, '/crm/rank', {'dataset_id': d})
    applications = []
    for offset in range(0, 700, 200):
        applications.extend(client.get('/api/v1/crm/applications', params={'dataset_id': d, 'offset': offset, 'limit': 200}).json()['rows'])
    indexed = {r['app_id']: r for r in applications}
    group_ids = []
    for product, expected in [('steklo-6-prozrachnoe', 'стекло'), ('zerkalo-4-list-2750', 'зеркала')]:
        q, _ = quote(client, d, catalog_product_id=product, processing={'kind': 'none'})
        recommended = post(client, '/crm/subject-rank', dict(dataset_id=d, quote_id=q['quote_id'], quote_revision=q['revision']))
        assert recommended['product_group'].casefold() == expected
        assert recommended['rows'] and recommended['observed_precision'] is None
        ids = {r['source_app_id'] for r in recommended['rows']}
        assert all(indexed[r['source_app_id']]['client_id'] == r['client_id'] and indexed[r['source_app_id']]['группа_товара'] == expected for r in recommended['rows'])
        group_ids.append(ids)
    assert not group_ids[0] & group_ids[1]
    unsupported, _ = quote(client, d, catalog_product_id='lakobel', processing={'kind': 'none'})
    no_evidence = post(client, '/crm/subject-rank', dict(dataset_id=d, quote_id=unsupported['quote_id'], quote_revision=unsupported['revision']))
    assert no_evidence['rows'] == [] and no_evidence['product_group'] is None
    assert no_evidence['no_evidence_reason']
    assert post(client, '/crm/rank', {'dataset_id': d}) == before
    saved = client.get('/api/v1/crm/subject-quotes', params={'dataset_id': d}).json()
    assert {q['catalog_product_id'] for q in saved} >= {'steklo-6-prozrachnoe', 'zerkalo-4-list-2750'}


def test_subject_binding_uses_current_sources_after_names_and_ids_change(tmp_path, uploads):
    renamed = []
    for name, payload in uploads:
        if name.endswith('.json'):
            kb = json.loads(payload)
            product = next(row for row in kb['товары'] if row['id'] == 'steklo-6-prozrachnoe')
            product.update(id='renamed-catalog-6', название='Стекло прозрачное 6 мм проверочное')
            payload = json.dumps(kb, ensure_ascii=False).encode()
        elif name in {'materials.csv', 'stock_open.csv', 'orders_open.csv', 'applications_open.csv'}:
            reader = csv.DictReader(io.StringIO(payload.decode('utf-8-sig')))
            fields, rows = reader.fieldnames, list(reader)
            for row in rows:
                if row.get('material_id') == 'clear-6':
                    row['material_id'] = 'renamed-material-6'
                    if 'название' in row:
                        row['название'] = 'Стекло прозрачное 6 мм проверочное'
                if 'app_id' in row:
                    row['app_id'], row['client_id'] = 'RENAMED-' + row['app_id'], 'RENAMED-' + row['client_id']
            stream = io.StringIO(newline='')
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
            payload = stream.getvalue().encode()
        renamed.append((name, payload))
    with TestClient(create_app(tmp_path, testing=True)) as client:
        client.get('/api/v1/session')
        source = import_dataset(client, renamed)
        d = post(client, f"/datasets/{source['dataset_id']}/working-copy", {})['dataset_id']
        q, _ = quote(client, d, catalog_product_id='renamed-catalog-6')
        assert q['material_id'] == 'renamed-material-6'
        result = post(client, '/crm/subject-rank', dict(dataset_id=d, quote_id=q['quote_id'], quote_revision=q['revision']))
        assert result['rows'] and result['product_group'] == 'Стекло'
        assert all(r['source_app_id'].startswith('RENAMED-') and r['client_id'].startswith('RENAMED-') for r in result['rows'])
