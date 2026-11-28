"""Protocol regressions: no recomputation when delivering pinned bytes."""

import csv
import hashlib
import io
import json
import time
import zipfile
from datetime import timedelta
from pathlib import Path

from conftest import import_dataset
from fastapi.testclient import TestClient
from integration.test_runtime import post

from glassflow.core.jobs import enqueue
from glassflow.core.models import DatasetRow, JobRow, ObjectRow
from glassflow.core.uow import write_transaction
from glassflow.main import create_app
from glassflow.modules.platform.accepted_delivery import router
from glassflow.modules.platform.budgets import create_budget, utc_now
from glassflow.modules.platform.runs import schedule_cards, schedule_improvement


def test_improvement_does_not_require_full_acceptance_and_is_bounded_once(client, imported):
    client.app.state.coordinator.stop()
    d = imported['dataset_id']
    budget = create_budget(80, 15, {'profile': 'extended', 'time_limit_seconds': 25})
    with write_transaction(client.app.state.session_factory) as session:
        job = enqueue(session, d, 'cutting', {'solver_config': {'profile': 'quick', 'time_limit_seconds': 5},
            'cutting_snapshot': {'config': {}}}, 'partial-run')
        job.state, job.result = 'completed', {'validated': True, 'metrics': {'covered_area_mm2': 500}}
        session.flush()
        run = ObjectRow(dataset_id=d, kind='run', id='partial-run', version=0,
            data={'modules': ['cutting', 'quality'], 'budget': budget})
        session.add(run)
        schedule_improvement(session, run)
        jid = run.data['budget']['improvement_job_id']
        improvement = session.get(JobRow, jid)
        assert improvement.input['solver_config']['profile'] == 'extended'
        assert improvement.input['run_budget']['deadline_utc'] == budget['deadline_utc']
        assert 'accepted_export_id' not in run.data
        schedule_improvement(session, run)
        assert run.data['budget']['improvement_job_id'] == jid
        assert session.query(JobRow).filter_by(run_id='partial-run').count() == 2
        expired = {**budget, 'work_deadline_utc': (utc_now() - timedelta(seconds=1)).isoformat()}
        run.data = {**run.data, 'budget': expired}
        schedule_improvement(session, run)
        assert session.query(JobRow).filter_by(run_id='partial-run').count() == 2


def test_pinned_download_survives_new_partial_deadline_and_restart(tmp_path, monkeypatch):
    """Synthetic accepted storage tests transport integrity, not domain correctness."""
    from glassflow.modules.platform import exports

    def unexpected(*args, **kwargs):
        raise AssertionError('Download invoked the exporter')

    monkeypatch.setattr(exports, 'export_run', unexpected)
    app = create_app(tmp_path, testing=True)
    app.include_router(router, prefix='/api/v1')
    content = {name: (name + '\naccepted utf8: стекло\n').encode() for name in
        ['solution.csv', 'answers.csv', 'picks.csv', 'verdicts.csv', 'sale_cards.csv', 'buyers_top50.csv']}
    hashes = {k: hashlib.sha256(v).hexdigest() for k, v in content.items()}
    manifest = dict(run_id='pinned-run', export_id='accepted-one', dataset_id='pinned-dataset',
        status='ready', files=hashes, result_refs={}, modules=[], validators={},
        solver={'profile': 'extended', 'time_limit_seconds': 600},
        module_provenance={'cutting': {'config': {'profile': 'quick', 'time_limit_seconds': 5}}})
    directory = tmp_path / 'exports/pinned-run/accepted-one'
    directory.mkdir(parents=True)
    for name, payload in content.items():
        (directory / name).write_bytes(payload)
    manifest_bytes = json.dumps(manifest, ensure_ascii=False).encode()
    (directory / 'manifest.json').write_bytes(manifest_bytes)
    with TestClient(app) as client:
        with write_transaction(app.state.session_factory) as session:
            session.add(DatasetRow(id='pinned-dataset', name='Synthetic pinned bytes', mode='contest',
                fingerprint='synthetic', source_hashes={}, row_counts={}))
            session.flush()
            session.add(ObjectRow(dataset_id='pinned-dataset', kind='run', id='pinned-run', version=0,
                data={**manifest, 'accepted_export_id': 'accepted-one', 'accepted_files': hashes,
                    'last_export_id': 'newer-partial', 'files': {}, 'status': 'running',
                    'budget': {'deadline_utc': '2000-01-01T00:00:00+00:00'}}))
        first = client.get('/api/v1/runs/pinned-run/accepted-result')
        assert first.status_code == 200, first.text
        assert first.json()['actual_solver']['profile'] == 'quick'
        assert first.json()['requested_solver']['profile'] == 'extended'
        archive = client.get(first.json()['archive_url'])
        assert archive.status_code == 200
        with zipfile.ZipFile(io.BytesIO(archive.content)) as package:
            assert set(package.namelist()) == {'results/' + n for n in content if n != 'buyers_top50.csv'} | {'buyers_top50.csv', 'manifest.json'}
            assert package.read('manifest.json') == manifest_bytes
            for name, payload in content.items():
                assert package.read(name if name == 'buyers_top50.csv' else 'results/' + name) == payload
    restarted = create_app(tmp_path, testing=True)
    restarted.include_router(router, prefix='/api/v1')
    with TestClient(restarted) as client:
        assert client.get('/api/v1/runs/pinned-run/accepted-result').json() == first.json()
        assert client.get(first.json()['archive_url']).content == archive.content
        (directory / 'answers.csv').write_bytes(b'tampered')
        assert client.get('/api/v1/runs/pinned-run/accepted-result').status_code == 409
        assert client.get(first.json()['archive_url']).status_code == 409


def test_real_partial_qa_does_not_prevent_extended_search_or_downloads(tmp_path, uploads):
    files = []
    for name, payload in uploads:
        if name == 'dialogs_open.csv':
            reader = csv.DictReader(io.StringIO(payload.decode('utf-8-sig')))
            fields, rows = reader.fieldnames, list(reader)
            rows[0].update(client='Почём зеркало 4 мм?', manager='Цена 99999 тг.')
            stream = io.StringIO(newline='')
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
            payload = stream.getvalue().encode()
        files.append((name, payload))
    root = Path(__file__).parents[2]
    with TestClient(create_app(tmp_path, testing=True)) as client:
        client.get('/api/v1/session')
        source = import_dataset(client, files)
        registry = client.post('/api/v1/buyers/import', params={'dataset_id': source['dataset_id']},
            files={'file': ('buyers.csv', (root / 'data/buyers/buyers.platform.csv').read_bytes()),
                   'evidence': ('evidence.json', (root / 'data/buyers/evidence.platform.json').read_bytes())},
            headers={'Idempotency-Key': 'partial-verified-buyers'})
        assert registry.status_code == 200 and registry.json()['status'] == 'verified'
        started = post(client, '/runs', dict(dataset_id=source['dataset_id'], config_version='partial-regression',
            buyer_registry_version=registry.json()['version'], total_budget_seconds=100, export_reserve_seconds=15,
            solver_config={'profile': 'extended', 'time_limit_seconds': 25, 'workers': 1, 'minimum_free_remnants': 5}))
        run_id = started['run_id']
        first = client.get('/api/v1/runs/' + run_id).json()
        deadline = time.monotonic() + 75
        while time.monotonic() < deadline:
            view = client.get('/api/v1/runs/' + run_id).json()
            jid = view['budget'].get('improvement_job_id')
            if jid:
                job = client.get('/api/v1/jobs/' + jid).json()
                if job['state'] == 'completed':
                    break
            time.sleep(.1)
        else:
            raise AssertionError(view)
        for _ in range(3):
            schedule_cards(client.app.state.session_factory)
        assert view['budget']['deadline_utc'] == first['budget']['deadline_utc']
        assert view['budget']['work_deadline_utc'] == first['budget']['work_deadline_utc']
        with client.app.state.session_factory() as session:
            jobs = session.query(JobRow).filter_by(run_id=run_id, kind='cutting').all()
            assert len(jobs) == 2
            assert {(j.input['phase'], j.input['solver_config']['profile']) for j in jobs} == {
                ('baseline', 'quick'), ('improvement', 'extended')}
        exported = post(client, f'/runs/{run_id}/export')
        assert exported['status'] == 'partial' and any('UNRESOLVED_VERDICT' in e for e in exported['errors'])
        assert 'verdicts.csv' not in exported['files'] and 'solution.csv' in exported['files']
        manifest = client.get(exported['files']['manifest.json']).json()
        assert manifest['validators']['cutting_official']['passed'] is True
        assert manifest.get('accepted_export_id') is None
        for name, url in exported['files'].items():
            response = client.get(url)
            assert response.status_code == 200
            if name != 'manifest.json':
                assert hashlib.sha256(response.content).hexdigest() == manifest['files'][name]
