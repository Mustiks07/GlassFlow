"""Bind reports to one actual frozen series; economics stays an explicit budget illustration.

This is an integrator audit tool. Employees use the economics wizard in the UI.
Existing artifacts and human-measurement requirements are never replaced.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import httpx
from audit_final_series import Frozen
from post_acceptance import ROOT, post, write_json

from glassflow.modules.platform.public_facts import verify_identity
from glassflow.modules.platform.reports import build_reports


def plan_ref(result):
    plan = result['accepted_cutting']['result']
    return f"plan:{result['manifest']['dataset_id']}:{plan['plan_id']}:{plan['revision']}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('exe', 'data', 'series', 'output', 'font'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--port', type=int, default=20160)
    parser.add_argument('--assumptions', type=Path,
        default=ROOT / 'docs/economics/NEXT_STAGE_SCENARIO_ASSUMPTIONS.json')
    args = parser.parse_args()
    args.exe, args.data, args.series, args.output = (p.resolve() for p in (args.exe, args.data, args.series, args.output))
    evidence_path = args.series / 'final-report-input.json'
    if args.output.exists() or evidence_path.exists() or (args.series / 'public-facts.json').exists():
        raise ValueError('Choose new output paths; existing results are protected')
    series = json.loads((args.series / 'series.json').read_text('utf-8'))
    stamp = json.loads((args.exe.parent / '_internal/glassflow/build-info.json').read_text('utf-8'))
    if series['status'] != 'passed' or series['runtime'] != stamp:
        raise ValueError('A passed series and its exact frozen runtime are required')
    readable = args.series / 'examples-readable-evidence.json'
    if not readable.exists():
        subprocess.run([sys.executable, str(ROOT / 'scripts/prepare_audit_examples.py'), '--series', str(args.series)], check=True)
    evidence = json.loads(readable.read_text('utf-8'))
    selected = series['selected']
    if evidence['manifest'] != selected['manifest']:
        raise ValueError('Examples differ from the selected accepted manifest')
    assumptions = json.loads(args.assumptions.read_text('utf-8'))
    service = Frozen(args.data, args.port, args.exe)
    service.start()
    client = httpx.Client(base_url=f'http://127.0.0.1:{args.port}', trust_env=False, timeout=60)
    try:
        client.headers['X-GlassFlow-Session'] = client.get('/api/v1/session').json()['session_token']
        facts_response = client.get(f"/api/v1/runs/{selected['run_id']}/public-facts")
        facts_response.raise_for_status()
        facts = facts_response.json()
        verify_identity(facts, selected['manifest'])
        projection = post(client, '/economics/projections', dict(dataset_id=series['source']['dataset_id'],
            name='Два режима GlassFlow: условный месяц без измерений труда',
            baseline_ref=plan_ref(series['baseline']), final_ref=plan_ref(selected),
            assumptions=assumptions['assumptions'], assumed_saved_seconds=assumptions['assumed_saved_seconds'],
            labor_assumption_basis=assumptions['labor_assumption_basis']))
        evidence.update(public_facts=facts, economic_projection=projection,
            economic_assumptions_scope=assumptions, visual_review='not_run')
        write_json(evidence_path, evidence)
        write_json(args.series / 'public-facts.json', facts)
        result = build_reports(evidence_path, args.output, args.font)
        print(json.dumps({'status': result['status'], 'run_id': selected['run_id'],
            'economics_mode': result['economics_mode'], 'visual_review': result['visual_review']}))
    finally:
        service.stop(client)
        client.close()


if __name__ == '__main__':
    main()
