"""Generated developer rehearsal against a real frozen EXE; never official/closed/human evidence.

Run only when the integrator grants a resource window. Generator unit tests start no workers.
Original organizer inputs, materials, KB, registry and validators are never modified.
"""

import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import zipfile
from contextlib import closing
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / 'inputs/PACK_for_teams'
SCOPE = 'generated_developer_rehearsal_not_official_closed_not_sealed_judge'
RELATIVE_INPUTS = ['1_ostatki/materials.csv', '1_ostatki/stock_open.csv', '1_ostatki/orders_open.csv',
    '2_assistant_crm/ksm_knowledge_base.json', '2_assistant_crm/questions_open.csv',
    '2_assistant_crm/applications_open.csv', '2_assistant_crm/dialogs_open.csv']
CENT = Decimal('0.01')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_csv(raw):
    return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True))


def csv_bytes(fields, rows):
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator='\r\n', extrasaction='raise')
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode('utf-8')


def money(value):
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), 'f')


def amount(length, width, quantity, thickness, edge=False):
    """Independent Decimal arithmetic, not the application's pricing/parser code."""
    rate = {6: Decimal(8000), 8: Decimal(12000)}[thickness]
    glass = (Decimal(length) * width * quantity * rate / 1_000_000).quantize(CENT, rounding=ROUND_HALF_UP)
    processing = (Decimal(2 * (length + width)) * quantity * 400 / 1000).quantize(CENT, rounding=ROUND_HALF_UP) if edge else Decimal(0)
    return glass + processing


def original_hashes():
    return {relative: sha((PACK / relative).read_bytes()) for relative in RELATIVE_INPUTS}


def generate_inputs(directory):
    """Create a deterministic new instance, protecting every existing destination."""
    if directory.exists():
        raise ValueError('Inputs destination must be new; previous evidence is protected')
    before = original_hashes()
    originals = {Path(p).name: (PACK / p).read_bytes() for p in RELATIVE_INPUTS}
    kb = json.loads(originals['ksm_knowledge_base.json'])
    rates = {p['id']: p.get('цена_за_м2_тг') for p in kb['товары']}
    assert rates['steklo-6-prozrachnoe'] == 8000 and rates['steklo-8-prozrachnoe'] == 12000
    materials = read_csv(originals['materials.csv'])
    by_material = {r['material_id']: r for r in materials}
    ids = list(by_material)
    stock = []
    for i in range(200):
        length, width = sorted((560 + (i * 137) % 1250, 380 + (i * 83) % 870), reverse=True)
        stock.append(dict(remnant_id=f'NR-R-{i:03}', material_id=ids[i % len(ids)],
            длина_мм=str(length), ширина_мм=str(width),
            возраст_дней=str((i * 29) % 800),
            дефект=str(int(i % 19 == 0)), место=f'Учебный стеллаж {i % 9 + 1}, ячейка {i // 9 + 1}'))
    orders = []
    for i in range(300):
        material = ids[i % len(ids)]
        if by_material[material]['закалённое'] == '1':
            candidate = [r for r in stock if r['material_id'] == material][(i // len(ids)) % 25]
            length, width = int(candidate['длина_мм']), int(candidate['ширина_мм'])
        else:
            length, width = sorted((120 + (i * 47) % 920, 90 + (i * 59) % 690), reverse=True)
        orders.append(dict(order_id=f'NR-O-{i // 3:03}', part_id=f'NR-P-{i:03}', material_id=material,
            длина_мм=str(length), ширина_мм=str(width), премиум=str(int(i % 11 == 0)), тип_изделия='Учебная панель новой геометрии'))
    applications = []
    template = read_csv(originals['applications_open.csv'])
    for i in range(260):
        row = {k: v for k, v in template[i].items() if k != 'вернулся_за_60_дней'}
        row.update(app_id=f'NR-A-{i:03}', client_id=f'NR-C-{i % 87:03}', день_года=str((i * 17) % 365),
            manager=f'M{i % 5 + 1}', сумма_тг=str(23000 + (i * 3167) % 415000),
            прошлых_заявок=str((i * 7) % 10), дней_с_последнего_контакта=str((i * 23) % 180),
            ответ_через_мин=str((i * 19) % 120))
        applications.append(row)
    questions, question_gold = [], {}
    words = {13: 'тринадцать штук', 21: 'двадцать одна штука', 25: 'двадцать пять штук'}
    for i in range(24):
        thickness = 6 if i >= 20 or i % 2 == 0 else 8
        length, width, quantity = 314 + i * 17, 187 + i * 13, [2, 3, 5, 7, 11, 13, 21, 25][i % 8]
        edge = i >= 20
        phrase = words.get(quantity, f'{quantity} шт')
        processing = 'с евро-кромкой по всем четырём сторонам' if edge else 'без обработки'
        text = f'Прозрачное стекло {thickness} мм, {length}×{width} мм, {phrase}, {processing}. Общая стоимость всех деталей?'
        qid = f'NR-Q-{i:02}'
        questions.append({'id': qid, 'question': text})
        question_gold[qid] = dict(kind='amount', total_tg=money(amount(length, width, quantity, thickness, edge)),
            quantity=quantity, dimensions_mm=[length, width], thickness_mm=thickness, euro_edge_all=edge,
            basis='Original KB rate; Decimal glass and processing lines rounded separately to 0.01')
    for i in range(6):
        qid, thickness, quantity = f'NR-Q-{24 + i:02}', 6 if i % 2 == 0 else 8, i + 3
        questions.append({'id': qid, 'question': f'Нужно {quantity} шт деталей из прозрачного стекла {thickness} мм, без обработки. Размеры пока неизвестны. Как посчитать общую стоимость заказа?'})
        question_gold[qid] = dict(kind='clarification', quantity=quantity, thickness_mm=thickness,
            missing='dimensions', required_stem='размер', total_tg=None)
    dialogs, dialog_gold = [], {}
    for i in range(10):
        length, width, quantity, thickness = 326 + i * 23, 219 + i * 11, i % 5 + 2, 6 if i % 2 == 0 else 8
        expected = amount(length, width, quantity, thickness)
        verdict = 'OK' if i < 5 else 'ERROR'
        stated = expected if verdict == 'OK' else expected + Decimal('137.25')
        did = f'NR-D-{i:02}'
        dialogs.append(dict(id=did, client=f'Стекло прозрачное {thickness} мм, {length}×{width} мм, {quantity} шт, без обработки. Сколько за все детали?',
            manager=f'Итого {money(stated)} тг.'))
        dialog_gold[did] = dict(verdict=verdict, correct=money(expected) if verdict == 'ERROR' else '',
            expected_total_tg=money(expected), stated_tg=money(stated), dimensions_mm=[length, width],
            quantity=quantity, thickness_mm=thickness, tolerance_tg='0.5')
    generated = {'materials.csv': originals['materials.csv'], 'ksm_knowledge_base.json': originals['ksm_knowledge_base.json']}
    for name, rows in [('stock_open.csv', stock), ('orders_open.csv', orders), ('applications_open.csv', applications),
                       ('questions_open.csv', questions), ('dialogs_open.csv', dialogs)]:
        generated[name] = csv_bytes(list(rows[0]), rows)
    counts = dict(stock=len(stock), orders=len(orders), questions=len(questions), applications=len(applications), dialogs=len(dialogs), materials=len(materials))
    assert counts == dict(stock=200, orders=300, questions=30, applications=260, dialogs=10, materials=8)
    assert len({r['part_id'] for r in orders}) == 300 and len({r['remnant_id'] for r in stock}) == 200
    assert len({r['app_id'] for r in applications}) == 260
    geometry_changed = {}
    for name, rows in [('stock_open.csv', stock), ('orders_open.csv', orders)]:
        original = read_csv(originals[name])
        changed = sum((a['длина_мм'], a['ширина_мм']) != (b['длина_мм'], b['ширина_мм'])
                      for a, b in zip(rows, original, strict=False))
        assert changed >= len(original) * .95, 'Changed IDs alone are not a new geometry'
        geometry_changed[name] = dict(compared=len(original), changed=changed, generated=len(rows))
    directory.mkdir(parents=True)
    for name, raw in generated.items():
        (directory / name).write_bytes(raw)
    gold = dict(scope=SCOPE, generator_version=1, questions=question_gold, dialogs=dialog_gold,
        original_hashes=before, input_hashes={name: sha(raw) for name, raw in generated.items()},
        counts=counts, geometry_changed=geometry_changed,
        limitations=['Developer-created public rehearsal; not independent sealed judge gold.',
            'No future-return labels; no official hidden KEY, live AI, human labor or submission claim.'])
    (directory / 'gold.json').write_text(json.dumps(gold, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    assert original_hashes() == before
    return generated, gold


def answer_total(text):
    normalized = text.replace('\u00a0', ' ').replace('\u202f', ' ')
    matches = re.findall(r'(?:итого(?:\s+предварительно)?|=)\s*(\d[\d ]*(?:[.,]\d+)?)\s*(?:₸|тг|тенге)', normalized, re.I)
    if not matches:
        raise AssertionError(f'No explicit calculated total in answer: {text}')
    return Decimal(matches[-1].replace(' ', '').replace(',', '.'))


def dimensions_clarification(answer, quantity):
    """Check the missing information, rather than one spelling of 'dimensions'."""
    text = answer.casefold()
    topic = 'размер' in text or ('длин' in text and 'ширин' in text)
    request = re.search(r'укаж|уточн|сообщ|пришл|нужн|необходим', text)
    preserves_quantity = re.search(rf'\b{quantity}\s*(?:детал|шт)', text)
    invented_total = re.search(
        r'(?:итого|всего|общая\s+(?:стоимость|сумма)|стоимость\s+заказа)'
        r'[^.!?\n]{0,60}\d[\d ]*(?:[.,]\d+)?\s*(?:₸|тг|тенге)', text)
    return bool(topic and request and preserves_quantity and not invented_total)


def verify_gold(directory, gold):
    answers = {r['id']: r['answer'] for r in read_csv((directory / 'answers.csv').read_bytes())}
    for qid, expected in gold['questions'].items():
        answer = answers[qid]
        if expected['kind'] == 'amount':
            total = answer_total(answer)
            target = Decimal(expected['total_tg'])
            assert abs(total - target) <= target * Decimal('0.005'), (qid, target, total, answer)
        else:
            if expected.get('missing') == 'dimensions':
                assert dimensions_clarification(answer, expected['quantity']), (qid, answer)
            else:
                assert expected['required_stem'] in answer.casefold(), (qid, answer)
            assert not re.search(r'итого\s+(?:предварительно\s+)?\d', answer, re.I), (qid, answer)
    verdicts = {r['id']: r for r in read_csv((directory / 'verdicts.csv').read_bytes())}
    for did, expected in gold['dialogs'].items():
        row = verdicts[did]
        assert row['verdict'] == expected['verdict'], (did, row, expected)
        if expected['verdict'] == 'ERROR':
            assert abs(Decimal(row['correct']) - Decimal(expected['correct'])) <= Decimal('0.5'), (did, row, expected)
        else:
            assert row['correct'] in ('', '0'), (did, row)
    return dict(assistant_numeric=24, assistant_clarifications=6, qa_ok=5, qa_error=5,
        scope='Developer Decimal expectations only; not official hidden accuracy')


def seed_from_stopped(source, destination, runtime_digest):
    """Copy a quiescent native store into a NEW private test directory, never edit it."""
    source, destination = source.resolve(), destination.resolve()
    if (destination.exists() or not source.is_dir() or source == destination
            or source in destination.parents or destination in source.parents):
        raise ValueError('Seed and new test data must be separate, existing source and fresh destination')
    if any((source / name).exists() for name in ('launch.json', 'pending-restore.json', 'glassflow.db-wal')):
        raise ValueError('Stop the seed host cleanly and complete recovery before copying')
    if any(p.is_symlink() for p in source.rglob('*')):
        raise ValueError('Native seed cannot contain symbolic links')
    database = source / 'glassflow.db'
    # The host is already proven stopped with no WAL. An ordinary read-only
    # connection to a WAL-mode database can itself create empty WAL/SHM files.
    # Immutable mode checks the checkpointed database without touching its tree.
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro&immutable=1', uri=True)) as connection:
        if connection.execute('PRAGMA quick_check').fetchone() != ('ok',):
            raise ValueError('Seed database did not pass read-only integrity checking')
    manifests = [json.loads(p.read_text(encoding='utf-8')) for p in
                 (source / 'exports').glob('*/*/manifest.json')]
    if (not any(m.get('status') == 'ready' for m in manifests)
            or any(m.get('build_info', {}).get('source_digest') != runtime_digest
                   or m.get('build_info', {}).get('frozen') is not True for m in manifests)):
        raise ValueError('Seed exports must belong to this exact native production source digest')

    def hashes(directory):
        return {p.relative_to(directory).as_posix(): sha(p.read_bytes())
                for p in sorted(directory.rglob('*')) if p.is_file()}

    original = hashes(source)
    shutil.copytree(source, destination)
    if hashes(destination) != original or hashes(source) != original:
        raise ValueError('Seed changed during the copy; preserve evidence and choose a new directory')
    return dict(scope='quiescent_private_native_store_copy',
                source_snapshot_sha256=sha(json.dumps(original, sort_keys=True).encode()),
                preserved_run_ids=sorted({m['run_id'] for m in manifests}), files=len(original))


def exercise(args, report, emit):
    import httpx
    from audit_final_series import Frozen
    from post_acceptance import (
        download,
        import_source,
        poll_run,
        post,
        verify_downloaded_contracts,
        write_json,
    )

    files, gold = generate_inputs(args.output / 'inputs')
    report['inputs'] = {k: v for k, v in gold.items() if k not in {'questions', 'dialogs'}}
    before = original_hashes()
    server = Frozen(args.data, args.port, args.exe)
    with httpx.Client(base_url=f'http://127.0.0.1:{args.port}', trust_env=False, timeout=60) as client:
        try:
            server.start()
            client.get('/api/v1/session').raise_for_status()
            source, registry = import_source(client, files, 'Generated developer rehearsal: new200/300 geometry', buyer_registry='independent-v4')
            report.update(source=source, registry=registry)
            requested = dict(profile='extended', seed=103, time_limit_seconds=args.seconds, workers=1, minimum_free_remnants=5)
            budget = max(90, args.seconds + 60)
            task = post(client, '/runs', dict(dataset_id=source['dataset_id'], config_version='night-generated-rehearsal-v1',
                ai_profile='local_limited', buyer_registry_version=registry['version'], solver_config=requested,
                total_budget_seconds=budget, export_reserve_seconds=20))
            report['run_id'] = task['run_id']
            emit(f"Started one actual frozen run {task['run_id']}; requested extended {args.seconds} s, whole budget {budget} s")
            first = poll_run(client, task['run_id'], complete=True, seconds=budget + 30)
            report['first_accepted_export_id'] = first['manifest']['accepted_export_id']
            # Observe the independent improvement; never invoke a new export to retrieve accepted bytes.
            deadline = time.monotonic() + budget + 30
            view = first
            while view['status'] == 'running' and time.monotonic() < deadline:
                time.sleep(.25)
                response = client.get('/api/v1/runs/' + task['run_id'])
                response.raise_for_status()
                view = response.json()
            assert view['status'] != 'running', view
            delivery_response = client.get(f"/api/v1/runs/{task['run_id']}/accepted-result")
            delivery_response.raise_for_status()
            delivery = delivery_response.json()
            report['downloaded_files'] = download(client, delivery, args.output / 'downloaded')
            directory = args.output / 'downloaded'
            manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
            assert manifest['status'] == 'ready' and manifest['run_id'] == task['run_id']
            assert manifest['validators']['cutting_official']['passed'] is True
            assert manifest['validators']['cutting_official']['script_sha256'] == sha((PACK / '1_ostatki/validate.py').read_bytes())
            assert manifest['export_id'] == view['manifest']['accepted_export_id'] == delivery['export_id']
            kind_files = dict(materials='materials.csv', kb='ksm_knowledge_base.json', stock='stock_open.csv',
                orders='orders_open.csv', questions='questions_open.csv', applications='applications_open.csv', dialogs='dialogs_open.csv')
            assert manifest['source_hashes'] == {kind: sha(files[name]) for kind, name in kind_files.items()}
            report['contracts'] = verify_downloaded_contracts(directory, files)
            report['gold_verification'] = verify_gold(directory, gold)
            cut_response = client.get('/api/v1/jobs/' + manifest['result_refs']['cutting']['job_id'])
            cut_response.raise_for_status()
            cut = cut_response.json()
            actual = cut['result']['provenance']['config']
            assert actual == manifest['module_provenance']['cutting']['config'] == manifest['solver'] == delivery['actual_solver']
            assert manifest['requested_solver'] == delivery['requested_solver']
            assert all(manifest['requested_solver'][k] == v for k, v in requested.items())
            assert actual['time_limit_seconds'] <= args.seconds or actual['profile'] == 'quick' and actual['time_limit_seconds'] <= 5
            report['solver'] = dict(actual=actual, requested=manifest['requested_solver'], result_ref=manifest['result_refs']['cutting'])
            report['budget'] = view['budget']
            improved = view['budget'].get('improvement_job_id')
            if args.seconds > 5:
                assert improved, 'Independent requested improvement was not dispatched'
                job_response = client.get('/api/v1/jobs/' + improved)
                job_response.raise_for_status()
                job = job_response.json()
                assert job['state'] == 'completed', job
                report['improvement'] = {k: job.get(k) for k in ('job_id', 'state', 'started_at', 'finished_at')}
                report['improvement']['provenance'] = job['result'].get('provenance')
            picks = read_csv((directory / 'picks.csv').read_bytes())
            assert len({r['app_id'] for r in picks}) == 25
            cards = read_csv((directory / 'sale_cards.csv').read_bytes())
            solution = read_csv((directory / 'solution.csv').read_bytes())
            used = {r['remnant_id'] for r in solution if r['remnant_id'] != 'NEW'}
            buyers = {r['name'] for r in read_csv((directory / 'buyers_top50.csv').read_bytes())}
            ownership = []
            stock = {r['remnant_id']: r for r in read_csv(files['stock_open.csv'])}
            materials = {r['material_id']: r for r in read_csv(files['materials.csv'])}
            for card in cards:
                rid = card['remnant_id']
                assert rid not in used
                top = card['top3_buyers'].split(';')
                assert len(top) == len(set(top)) == 3 and set(top) <= buyers
                response = client.get('/api/v1/remnants/' + rid, params={'dataset_id': manifest['dataset_id']})
                response.raise_for_status()
                remnant = response.json()
                assert remnant['status'] == 'available' and remnant.get('active_reservation_id') is None
                original = stock[rid]
                assert remnant['material_id'] == original['material_id']
                assert remnant['dimensions'] == dict(length_mm=int(original['длина_мм']), width_mm=int(original['ширина_мм']))
                equivalent = Decimal(original['длина_мм']) * Decimal(original['ширина_мм']) * Decimal(materials[original['material_id']]['цена_нового_стекла_тг_за_м2']) / 1_000_000
                assert equivalent * Decimal('.30') <= Decimal(card['price_tg']) <= equivalent * Decimal('.70')
                ownership.append(dict(remnant_id=rid, status=remnant['status'], reservation_id=remnant.get('active_reservation_id')))
            report['cards_free_ownership'] = ownership
            metrics = client.get('/api/v1/analytics/managers', params={'dataset_id': manifest['dataset_id']})
            metrics.raise_for_status()
            assert all(row['returns']['value'] is None and row['returns']['denominator'] == 0 for row in metrics.json())
            assert manifest['official_accuracy']['crm'] is None
            report['return_metric'] = 'N/A: future return label absent; no measured return accuracy claimed'
            command = [sys.executable, '-X', 'utf8', str(PACK / '1_ostatki/validate.py'),
                str(args.output / 'inputs/stock_open.csv'), str(args.output / 'inputs/orders_open.csv'),
                str(directory / 'solution.csv'), str(args.output / 'inputs/materials.csv')]
            checked = subprocess.run(command, capture_output=True, encoding='utf-8', timeout=30)
            assert checked.returncode == 0 and re.search(r'RESULT .*invalid=0\b', checked.stdout), checked.stdout + checked.stderr
            assert 'не указано в решении: 0' in checked.stdout
            report['original_validator'] = dict(command=command, exit_code=checked.returncode,
                stdout=checked.stdout, stderr=checked.stderr, sha256=sha((PACK / '1_ostatki/validate.py').read_bytes()))
            (args.output / 'validator.stdout.txt').write_text(checked.stdout + checked.stderr, encoding='utf-8')
            archive = client.get(delivery['archive_url'])
            archive.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(archive.content)) as accepted_zip:
                assert set(accepted_zip.namelist()) == {'results/' + name for name in ['solution.csv', 'answers.csv', 'picks.csv', 'verdicts.csv', 'sale_cards.csv']} | {'buyers_top50.csv', 'manifest.json'}
                for name in delivery['files']:
                    archived_name = name if name in {'buyers_top50.csv', 'manifest.json'} else 'results/' + name
                    assert accepted_zip.read(archived_name) == (directory / name).read_bytes()
            (args.output / 'accepted-result.zip').write_bytes(archive.content)
            report['accepted_archive'] = dict(bytes=len(archive.content), sha256=sha(archive.content))
            assert original_hashes() == before
            report['status'] = 'passed'
            write_json(args.output / 'accepted-manifest.json', manifest)
            emit('PASS: new geometry,30 answers,10 Decimal QA verdicts,25 unique applications,5 free cards, pinned bytes and original validator')
        finally:
            server.stop(client)


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--port', type=int, default=19893)
    parser.add_argument('--seconds', type=int, default=25)
    parser.add_argument('--seed-data-from-stopped', type=Path,
                        help='Optional quiescent private OPEN store; copied to fresh --data, never modified')
    args = parser.parse_args()
    args.exe, args.data, args.output = args.exe.resolve(), args.data.resolve(), args.output.resolve()
    if args.data.exists() or args.output.exists():
        raise ValueError('Both data and output directories must be fresh')
    if args.data == args.output or args.data in args.output.parents or args.output in args.data.parents:
        raise ValueError('Data and output must be separate non-overlapping directories')
    if not 1 <= args.seconds <= 600 or not 1024 <= args.port <= 65535:
        raise ValueError('Use 1–600 solver seconds and an unprivileged TCP port')
    exe_bytes = args.exe.read_bytes()
    if exe_bytes[:2] != b'MZ':
        raise ValueError('An actual Windows EXE is required')
    stamp = json.loads((args.exe.parent / '_internal/glassflow/build-info.json').read_text(encoding='utf-8'))
    args.output.mkdir(parents=True)
    report = dict(status='running', scope=SCOPE, exe=str(args.exe), exe_sha256=sha(exe_bytes), build_stamp=stamp,
        transport='actual_frozen_windows_tcp', official_closed='not_run', sealed_judge='not_run',
        live_ai='not_run_local_limited', human_first_use='not_run', human_labor='not_run',
        partial_protocol='not_run_here; separate integrator native protocol', original_hashes=original_hashes())
    def emit(message):
        print(message, flush=True)
        with (args.output / 'stdout.txt').open('a', encoding='utf-8') as handle:
            handle.write(message + '\n')
    started = time.monotonic()
    try:
        emit(f'Generated developer rehearsal only; EXE SHA256 {report["exe_sha256"]}')
        if args.seed_data_from_stopped:
            report['seed_copy'] = seed_from_stopped(args.seed_data_from_stopped, args.data, stamp['source_digest'])
        exercise(args, report, emit)
    except BaseException as exc:
        report.update(status='failed', failure=f'{type(exc).__name__}: {exc}')
        emit(report['failure'])
        raise
    finally:
        report['observer_seconds'] = round(time.monotonic() - started, 3)
        (args.output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        emit(f"{report['status']}; scope={SCOPE}; elapsed={report['observer_seconds']}s")


if __name__ == '__main__':
    main()
