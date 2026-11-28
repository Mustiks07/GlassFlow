"""Run the existing changed-input/partial/cancel/restart acceptance against an owned EXE."""
import argparse
import json
import subprocess
import time
from pathlib import Path

import post_acceptance as protocol
from audit_final_series import Frozen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--port', type=int, default=20120)
    args = parser.parse_args()
    args.exe, args.data, args.output = args.exe.resolve(), args.data.resolve(), args.output.resolve()
    if args.data.exists() or args.output.exists():
        raise ValueError('Choose new directories; preserve previous evidence')
    report = dict(source_sha=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
        runtime=json.loads((args.exe.parent / '_internal/glassflow/build-info.json').read_text('utf-8')),
        transport='actual_frozen_windows_tcp', online_ai='not_run', human_measurements='not_run',
        official_hidden_accuracy='not_run_no_changed_input_KEY', status='running')
    protocol.Service = lambda data, port: Frozen(data, port, args.exe)
    begin = time.monotonic()
    try:
        protocol.exercise(args, report)
    except Exception as exc:
        report.update(status='failed', failure=f'{type(exc).__name__}: {exc}')
        raise
    finally:
        report['total_observer_seconds'] = round(time.monotonic() - begin, 3)
        protocol.write_json(args.output / 'report.json', report)
        print(json.dumps({k: report[k] for k in ('status', 'source_sha', 'total_observer_seconds')}))
    if report['status'] != 'passed':
        raise SystemExit(2)


if __name__ == '__main__':
    main()
