"""Replay disclosed physical regressions over real frozen Windows TCP and backup/restore.

The test inputs and equipment profile are explicit synthetic engineering data.
No TestClient, DB mutation, provider calls or human-labor claim is used by this run.
"""

import argparse
import importlib.util
import json
from pathlib import Path

import httpx
from audit_final_series import Frozen
from post_acceptance import ROOT, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--port', type=int, default=20140)
    args = parser.parse_args()
    args.exe, args.data, args.output = args.exe.resolve(), args.data.resolve(), args.output.resolve()
    if args.data.exists() or args.output.exists():
        raise ValueError('Choose new paths; previous results are protected')
    spec = importlib.util.spec_from_file_location('disclosed_physical_protocol',
        ROOT / 'tests/next_acceptance/test_independent_scenarios_production.py')
    protocol = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(protocol)
    post = protocol.post
    report = dict(status='running', transport='actual_frozen_windows_tcp',
        runtime=json.loads((args.exe.parent / '_internal/glassflow/build-info.json').read_text('utf-8')),
        scope='disclosed_regression_new_process_not_blind_exam', provider_calls=0, human_measurements='not_run',
        clean_machine='not_run_developer_windows', physical_fabrication='not_run_synthetic_operator_acknowledgements',
        checks=[])
    service = Frozen(args.data, args.port, args.exe)
    service.start()

    def connect():
        client = httpx.Client(base_url=f'http://127.0.0.1:{args.port}', trust_env=False, timeout=30)
        client.headers['X-GlassFlow-Session'] = client.get('/api/v1/session').json()['session_token']
        return client

    client = connect()
    try:
        source = protocol.h.frozen.imported(client)
        working = post(client, f"/datasets/{source['dataset_id']}/working-copy", {'name': 'Frozen physical restore regression'})
        d, kb = working['dataset_id'], source['kb_version']
        _, _, usage, _, built = protocol.prepared_production(client, d, kb, child_id='NATIVE-verified-child')
        route = f"/cutting/executions/{usage['execution_ref']}/progress"
        progress = post(client, route, dict(dataset_id=d, expected_version=0, completed_operations={'NX-R73': 1},
            operator='native-test-warehouse', note='Synthetic protocol: first operation physically acknowledged'))
        assert not progress['complete']
        before = client.get('/api/v1' + f"/cutting/executions/{usage['execution_ref']}/production", params={'dataset_id': d}).json()
        backup = post(client, '/system/backup')
        assert backup['integrity'] == 'ok'
        service.stop(client)
        client.close()
        service.start()
        client = connect()
        after = client.get('/api/v1' + f"/cutting/executions/{usage['execution_ref']}/production", params={'dataset_id': d}).json()
        assert after == before
        report['checks'].append('partial_program_and_identity_survive_real_process_restart')
        restored = post(client, '/system/restore', {'backup_id': backup['backup_id'], 'confirm_replace': True})
        assert restored['status'] == 'pending_restart'
        service.stop(client)
        client.close()
        service.start()
        client = connect()
        after = client.get('/api/v1' + f"/cutting/executions/{usage['execution_ref']}/production", params={'dataset_id': d}).json()
        assert after == before
        report['checks'].append('partial_program_and_identity_survive_canonical_backup_restore')
        complete_body = dict(dataset_id=d, expected_version=progress['version'],
            completed_operations={'NX-R73': len(built['program']['operations'])}, operator='native-test-warehouse',
            note='Synthetic protocol: remaining operations acknowledged')
        post(client, route, complete_body | {'expected_version': progress['version'] + 99}, status=409)
        unchanged = client.get('/api/v1' + f"/cutting/executions/{usage['execution_ref']}/production", params={'dataset_id': d}).json()
        assert unchanged == before
        assert post(client, route, complete_body)['complete']
        receipt = post(client, '/material-use', usage)
        assert post(client, '/material-use', usage)['usage_id'] == receipt['usage_id']
        child = client.get('/api/v1/remnants/NATIVE-verified-child', params={'dataset_id': d}).json()
        assert child['status'] == 'available' and not child['original']
        report['checks'].append('stale_progress_rolls_back_then_resume_consumes_once_and_creates_verified_child')
        next_order = protocol.h.ordered(client, d, kb, child['remnant_id'], 21, 17)
        execution = protocol.h.manufactured(client, next_order)
        dims = child['dimensions']
        assert min(dims.values()) > 60
        output = protocol.h.output_body(client, d, child['remnant_id'], execution, 'NATIVE-second-generation',
            dims['length_mm'] - 50, dims['width_mm'] - 50, 40, 40)
        grandchild = post(client, f"/remnants/{child['remnant_id']}/children", output)['children'][0]
        assert grandchild['status'] == 'available' and not grandchild['original']
        report['checks'].append('verified_child_used_in_next_order_and_second_generation_created_once')
        report.update(status='passed', dataset_id=d, execution_ref=usage['execution_ref'],
            usage_id=receipt['usage_id'], backup=backup)
    except Exception as exc:
        report.update(status='failed', failure=f'{type(exc).__name__}: {exc}')
        raise
    finally:
        service.stop(client)
        client.close()
        write_json(args.output / 'report.json', report)
        print(json.dumps({'status': report['status'], 'checks': report['checks']}))


if __name__ == '__main__':
    main()
