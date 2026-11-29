"""Working CSV server guards; synthetic port is explicit, never native acceptance."""

import csv
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from glassflow.core.models import ObjectRow
from glassflow.main import create_app
from glassflow.modules.platform.exports import csv_bytes

from .test_sales import SyntheticSource, synthetic_registry


class CommittedSource(SyntheticSource):
    def get_plan(self, session, dataset_id, plan_id):
        return super().get_plan(session, dataset_id, plan_id).model_copy(update={'status': 'committed'})


def post(client, route, body=None, **kwargs):
    response = client.post('/api/v1' + route, json=body,
        headers={'Idempotency-Key': f'working-export:{route}:{post.counter}'}, **kwargs)
    post.counter += 1
    assert response.status_code == 200, response.text
    return response.json()


post.counter = 0


@pytest.fixture
def working(client, imported, services):
    d = post(client, f"/datasets/{imported['dataset_id']}/working-copy", {})['dataset_id']
    services.sales_source = CommittedSource()
    services.sales_source.unavailable = set()
    raw, proof = synthetic_registry()
    buyer = post(client, '/buyers/import', params={'dataset_id': d}, files={
        'file': ('synthetic-buyers.csv', raw), 'evidence': ('synthetic-evidence.json', proof)})
    request = {'dataset_id': d, 'plan_id': 'synthetic-committed', 'plan_revision': 1,
               'buyer_registry_version': buyer['version']}
    cards = post(client, '/sale-cards', request)
    return client, d, cards, request, services


def export_body(dataset_id, cards):
    return {'dataset_id': dataset_id, 'cards': [
        {'card_id': card['card_id'], 'expected_version': card['version']} for card in cards]}


def rejected(response, status, code=None):
    assert response.status_code == status, response.text
    assert response.headers['content-type'].startswith('application/json')
    assert 'content-disposition' not in response.headers
    assert not response.content.startswith(b'remnant_id,')
    if code:
        assert response.json()['code'] == code, response.text


def test_positive_exact_canonical_csv_is_read_only_and_not_an_accepted_export(working):
    client, d, cards, _, _ = working
    factory = client.app.state.session_factory
    statements = []
    engine = factory.kw['bind']

    def observe(connection, cursor, statement, parameters, context, many):
        statements.append((connection, statement.strip().upper(), parameters))

    event.listen(engine, 'before_cursor_execute', observe)
    try:
        # The engine also observes coordinator polling on other connections.
        # Force an unrelated SELECT ahead of the endpoint's own transaction.
        with engine.connect() as unrelated:
            unrelated.exec_driver_sql('SELECT 1')
            response = client.post('/api/v1/sale-cards/export', json=export_body(d, cards))
    finally:
        event.remove(engine, 'before_cursor_execute', observe)
    assert response.status_code == 200, response.text
    assert response.headers['content-type'].startswith('text/csv')
    assert 'GlassFlow-working-sale-cards.csv' in response.headers['content-disposition']
    fields = ['remnant_id', 'title', 'price_tg', 'description', 'target_buyer', 'top3_buyers']
    expected = [{key: ';'.join(card[key]) if key == 'top3_buyers' else card[key] for key in fields} for card in cards]
    assert response.content == csv_bytes('sale_cards.csv', expected)
    assert len(list(csv.DictReader(io.StringIO(response.text)))) == 5
    assert not response.content.startswith(b'\xef\xbb\xbf')
    card_ids = {card['card_id'] for card in cards}
    card_reads = [(connection, card_id)
                  for connection, statement, parameters in statements
                  if statement.startswith('SELECT') and 'FROM PLATFORM_OBJECTS' in statement
                  for card_id in card_ids.intersection(parameters)]
    assert {card_id for _, card_id in card_reads} == card_ids
    assert len({connection for connection, _ in card_reads}) == 1
    export_connection = card_reads[0][0]
    assert export_connection is not unrelated
    assert any(connection is unrelated and statement == 'SELECT 1' for connection, statement, _ in statements)
    own_sql = [statement for connection, statement, _ in statements if connection is export_connection]
    first_read = next(index for index, statement in enumerate(own_sql) if statement.startswith('SELECT'))
    assert 'BEGIN' in own_sql[:first_read]
    assert not any(statement.startswith(('UPDATE', 'INSERT', 'DELETE', 'COMMIT')) for statement in own_sql)
    repeated = client.post('/api/v1/sale-cards/export', json=export_body(d, cards), headers={'Idempotency-Key': 'read-export'})
    assert repeated.content == response.content


@pytest.mark.parametrize('length', [4, 6])
def test_exactly_five_and_no_partial_csv(working, length):
    client, d, cards, _, _ = working
    body = export_body(d, cards)
    body['cards'] = body['cards'][:length] if length == 4 else body['cards'] + body['cards'][:1]
    rejected(client.post('/api/v1/sale-cards/export', json=body), 422)


def test_duplicate_ids_are_rejected_before_reading_cards(working):
    client, d, cards, _, _ = working
    body = export_body(d, cards)
    body['cards'][-1] = body['cards'][0]
    rejected(client.post('/api/v1/sale-cards/export', json=body), 422)


def test_stale_expected_version_direct_post_has_no_partial_csv(working):
    client, d, cards, _, _ = working
    response = client.patch('/api/v1/sale-cards/' + cards[-1]['card_id'], json={
        'dataset_id': d, 'expected_version': cards[-1]['version'], 'factor': '0.30'},
        headers={'Idempotency-Key': 'change-price'})
    assert response.status_code == 200
    rejected(client.post('/api/v1/sale-cards/export', json=export_body(d, cards)), 409, 'VERSION_CONFLICT')


@pytest.mark.parametrize('other', ['plan', 'registry'])
def test_mixed_plan_or_registry_is_rejected(working, other):
    client, d, cards, request, _ = working
    request = dict(request)
    if other == 'plan':
        request['plan_id'] = 'another-plan'
    else:
        raw, proof = synthetic_registry()
        evidence = json.loads(proof)
        evidence['records'][0]['reviewer'] = 'another synthetic review version'
        request['buyer_registry_version'] = post(client, '/buyers/import', params={'dataset_id': d}, files={
            'file': ('synthetic-buyers.csv', raw), 'evidence': ('synthetic-evidence.json', json.dumps(evidence).encode())})['version']
    others = post(client, '/sale-cards', request)
    mixed = cards[:4] + others[-1:]
    rejected(client.post('/api/v1/sale-cards/export', json=export_body(d, mixed)), 409, 'CARD_SET_MISMATCH')


def test_reserved_piece_is_rechecked_even_with_same_export_key_without_writes(working):
    client, d, cards, _, services = working
    body = export_body(d, cards)
    assert client.post('/api/v1/sale-cards/export', json=body, headers={'Idempotency-Key': 'same'}).status_code == 200
    services.sales_source.unavailable = {cards[-1]['remnant_id']}
    rejected(client.post('/api/v1/sale-cards/export', json=body, headers={'Idempotency-Key': 'same'}), 409, 'STALE_CARD')
    with client.app.state.session_factory() as session:
        row = session.get(ObjectRow, (d, 'sale_card', cards[-1]['card_id']))
        assert row.data['status'] == 'ready' and row.version == cards[-1]['version']


def test_foreign_dataset_and_unconfirmed_plan_are_rejected(working):
    client, d, cards, _, services = working
    other = post(client, f'/datasets/{d}/working-copy', {})['dataset_id']
    rejected(client.post('/api/v1/sale-cards/export', json=export_body(other, cards)), 404)
    services.sales_source = SyntheticSource()
    services.sales_source.unavailable = set()
    rejected(client.post('/api/v1/sale-cards/export', json=export_body(d, cards)), 409, 'PLAN_CONFIRMATION_REQUIRED')


def test_public_buyer_edit_keeps_description_and_export_in_agreement(working):
    client, d, cards, request, _ = working
    matches = client.get('/api/v1/buyers/matches', params={'dataset_id': d,
        'version': request['buyer_registry_version'], 'remnant_id': cards[0]['remnant_id']}).json()
    replacement = [match for match in matches if match['buyer_id'] not in cards[0]['top3_buyer_ids']][:3]
    response = client.patch('/api/v1/sale-cards/' + cards[0]['card_id'], json={
        'dataset_id': d, 'expected_version': cards[0]['version'],
        'top3_buyer_ids': [match['buyer_id'] for match in replacement]}, headers={'Idempotency-Key': 'buyer-edit'})
    assert response.status_code == 200, response.text
    cards[0] = response.json()
    assert cards[0]['target_buyer'] == replacement[0]['name']
    assert replacement[0]['name'] in cards[0]['description']
    exported = client.post('/api/v1/sale-cards/export', json=export_body(d, cards))
    assert exported.status_code == 200, exported.text
    first = next(csv.DictReader(io.StringIO(exported.text)))
    assert first['target_buyer'] == replacement[0]['name'] and replacement[0]['name'] in first['description']


def test_real_c2_committed_plan_reads_one_wal_snapshot_without_status_flush(tmp_path, monkeypatch):
    """Real import/C2/job/commit/v4; concurrent writer proves the read transaction is real."""
    root = Path(__file__).resolve().parents[2]
    pack = root / 'inputs/PACK_for_teams'
    paths = ['1_ostatki/materials.csv', '1_ostatki/stock_open.csv', '1_ostatki/orders_open.csv',
             '2_assistant_crm/questions_open.csv', '2_assistant_crm/dialogs_open.csv',
             '2_assistant_crm/applications_open.csv', '2_assistant_crm/ksm_knowledge_base.json']
    uploads = {Path(path).name: (pack / path).read_bytes() for path in paths}
    for name, rows in {
        'stock_open.csv': [{'remnant_id': f'CSV-R{i}', 'material_id': 'clear-6', 'длина_мм': '600',
            'ширина_мм': '400', 'возраст_дней': '1', 'дефект': '0', 'место': 'Учебный экспорт'} for i in range(8)],
        'orders_open.csv': [{'order_id': 'CSV-O1', 'part_id': 'CSV-P1', 'material_id': 'clear-6',
            'длина_мм': '200', 'ширина_мм': '100', 'премиум': '0', 'тип_изделия': 'полка'}],
    }.items():
        columns = next(csv.reader(io.StringIO(uploads[name].decode('utf-8-sig'))))
        output = io.StringIO(newline='')
        writer = csv.DictWriter(output, fieldnames=columns, lineterminator='\r\n')
        writer.writeheader()
        writer.writerows(rows)
        uploads[name] = output.getvalue().encode('utf-8')
    with TestClient(create_app(tmp_path, testing=True)) as client:
        client.get('/api/v1/session')
        preview = post(client, '/imports/preview', files=[('files', (name, raw)) for name, raw in uploads.items()])
        assert not preview['errors']
        source = post(client, f"/imports/{preview['import_id']}/commit", {'name': 'Real C2 working CSV test'})
        d = post(client, f"/datasets/{source['dataset_id']}/working-copy", {})['dataset_id']
        buyer = post(client, '/buyers/import', params={'dataset_id': d}, files={
            'file': ('v4.csv', (root / 'data/buyers/buyers.independent-v4.csv').read_bytes()),
            'evidence': ('v4.json', (root / 'data/buyers/evidence.independent-v4.json').read_bytes())})
        assert buyer['status'] == 'verified'
        response = client.post('/api/v1/cutting/solve', json={'dataset_id': d,
            'config': {'profile': 'quick', 'time_limit_seconds': 1, 'workers': 1, 'minimum_free_remnants': 5}})
        assert response.status_code == 202, response.text
        job = response.json()
        deadline = time.monotonic() + 40
        while job['state'] in {'queued', 'running'}:
            assert time.monotonic() < deadline
            time.sleep(.1)
            job = client.get('/api/v1/jobs/' + job['job_id']).json()
        assert job['state'] == 'completed', job
        plan = job['result']
        assert len({row['remnant_id'] for row in plan['placements']}) == 1
        used = plan['placements'][0]['remnant_id']
        committed = post(client, '/plans/' + plan['plan_id'] + '/commit', {'dataset_id': d,
            'plan_revision': plan['revision'], 'expected_remnant_versions': {used: 0}, 'owner_context': 'real-c2-export'})
        assert committed['plan']['status'] == 'committed'
        cards = post(client, '/sale-cards', {'dataset_id': d, 'plan_id': plan['plan_id'],
            'plan_revision': plan['revision'], 'buyer_registry_version': buyer['version']})
        assert len(cards) == 5
        victim = client.get('/api/v1/remnants/' + cards[-1]['remnant_id'], params={'dataset_id': d}).json()
        adapter = client.app.state.services.sales_source
        real_get = adapter.get_remnant
        statements, reader_connections, writes = [], [], []
        triggered = False
        engine = client.app.state.session_factory.kw['bind']

        def observe(connection, cursor, statement, parameters, context, many):
            statements.append((id(connection), statement.strip().upper()))

        def during_read(session, dataset_id, rid):
            nonlocal triggered
            current = real_get(session, dataset_id, rid)
            reader_connections.append(id(session.connection()))
            if not triggered:
                triggered = True

                def reserve():
                    return client.post('/api/v1/remnants/' + victim['remnant_id'] + '/reserve', json={
                        'dataset_id': d, 'expected_version': victim['version'], 'material_id': victim['material_id'],
                        'dimensions': {'length_mm': 100, 'width_mm': 100}, 'owner_context': 'concurrent-snapshot-writer'},
                        headers={'Idempotency-Key': 'snapshot-writer'})

                with ThreadPoolExecutor(max_workers=1) as executor:
                    writes.append(executor.submit(reserve).result(timeout=15))
                assert writes[-1].status_code == 200, writes[-1].text
            return current

        event.listen(engine, 'before_cursor_execute', observe)
        monkeypatch.setattr(adapter, 'get_remnant', during_read)
        try:
            exported = client.post('/api/v1/sale-cards/export', json=export_body(d, cards))
        finally:
            monkeypatch.setattr(adapter, 'get_remnant', real_get)
            event.remove(engine, 'before_cursor_execute', observe)
        assert exported.status_code == 200, exported.text
        assert len(list(csv.DictReader(io.StringIO(exported.text)))) == 5
        assert triggered and len(set(reader_connections)) == 1
        own_sql = [statement for connection, statement in statements if connection == reader_connections[0]]
        first_select = next(index for index, statement in enumerate(own_sql) if statement.startswith('SELECT'))
        assert 'BEGIN' in own_sql[:first_select]
        assert not any(statement.startswith(('UPDATE', 'INSERT', 'DELETE', 'COMMIT')) for statement in own_sql)
        rejected(client.post('/api/v1/sale-cards/export', json=export_body(d, cards)), 409, 'STALE_CARD')
