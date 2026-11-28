"""Generator-only checks. No frozen host, optimizer, model or existing output replay."""

import importlib.util
import json
import sqlite3
from contextlib import closing
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
spec = importlib.util.spec_from_file_location('night_rehearsal_generator', ROOT / 'scripts/night_rehearsal.py')
rehearsal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rehearsal)


@pytest.fixture
def generated(tmp_path):
    directory = tmp_path / 'new-instance'
    files, gold = rehearsal.generate_inputs(directory)
    return directory, files, gold


def test_new_instance_counts_geometry_and_original_byte_preservation(generated):
    directory, files, gold = generated
    pack = ROOT / 'inputs/PACK_for_teams'
    counts = {'stock_open.csv': 200, 'orders_open.csv': 300, 'questions_open.csv': 30,
              'applications_open.csv': 260, 'dialogs_open.csv': 10}
    for name, count in counts.items():
        rows = rehearsal.read_csv(files[name])
        assert len(rows) == count
        assert (directory / name).read_bytes() == files[name]
        assert len({next(iter(r.values())) for r in rows}) == (100 if name == 'orders_open.csv' else count)
    for name, relative in [('materials.csv', '1_ostatki/materials.csv'),
                           ('ksm_knowledge_base.json', '2_assistant_crm/ksm_knowledge_base.json')]:
        assert files[name] == (pack / relative).read_bytes()
    for name in ['stock_open.csv', 'orders_open.csv']:
        original = rehearsal.read_csv((pack / '1_ostatki' / name).read_bytes())
        new = rehearsal.read_csv(files[name])
        changed = sum((a['длина_мм'], a['ширина_мм']) != (b['длина_мм'], b['ширина_мм']) for a, b in zip(new, original, strict=False))
        assert changed >= len(original) * .95
    applications = rehearsal.read_csv(files['applications_open.csv'])
    assert all('вернулся_за_60_дней' not in row for row in applications)
    assert all(row['app_id'].startswith('NR-A-') and row['client_id'].startswith('NR-C-') for row in applications)
    assert gold['scope'] == rehearsal.SCOPE
    assert rehearsal.original_hashes() == gold['original_hashes']
    assert json.loads((directory / 'gold.json').read_text(encoding='utf-8')) == gold


def test_decimal_expectations_are_independent_and_balanced(generated):
    _, files, gold = generated
    assert len(gold['questions']) == 30 and len(gold['dialogs']) == 10
    numeric = [r for r in gold['questions'].values() if r['kind'] == 'amount']
    assert len(numeric) == 24
    assert len([r for r in gold['questions'].values() if r['kind'] == 'clarification']) == 6
    assert {r['verdict'] for r in gold['dialogs'].values()} == {'OK', 'ERROR'}
    assert sum(r['verdict'] == 'OK' for r in gold['dialogs'].values()) == 5
    for row in numeric + list(gold['dialogs'].values()):
        length, width = row['dimensions_mm']
        rate = Decimal('8000') if row['thickness_mm'] == 6 else Decimal('12000')
        expected = (Decimal(length * width * row['quantity']) * rate / 1_000_000).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
        if row.get('euro_edge_all'):
            expected += (Decimal(2 * (length + width) * row['quantity']) * Decimal('400') / 1000).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
        assert Decimal(row.get('total_tg', row.get('expected_total_tg'))) == expected
        if row.get('verdict') == 'ERROR':
            assert Decimal(row['correct']) == expected
            assert abs(Decimal(row['stated_tg']) - expected) > Decimal('.5')
    questions = rehearsal.read_csv(files['questions_open.csv'])
    assert len({r['question'] for r in questions}) == 30
    assert any('двадцать пять' in r['question'] for r in questions)
    assert any('двадцать одна' in r['question'] for r in questions)


def test_generated_files_pass_real_import_preview_without_starting_workers(client, generated):
    _, files, _ = generated
    response = client.post('/api/v1/imports/preview', files=[('files', (name, raw)) for name, raw in files.items()])
    assert response.status_code == 200, response.text
    assert response.json()['errors'] == [], response.json()


def test_existing_evidence_destination_is_never_overwritten(generated):
    directory, _, _ = generated
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    with pytest.raises(ValueError, match='must be new'):
        rehearsal.generate_inputs(directory)
    assert before == {p.name: p.read_bytes() for p in directory.iterdir()}


def test_gold_checker_rejects_wrong_total_not_just_an_expected_number_somewhere(generated):
    directory, _, gold = generated
    answers = []
    for qid, expected in gold['questions'].items():
        text = (f"Итого предварительно {expected['total_tg']} ₸" if expected['kind'] == 'amount'
                else f"Пришлите размеры {expected['quantity']} деталей в мм.")
        answers.append(dict(id=qid, answer=text))
    verdicts = [dict(id=did, verdict=row['verdict'], correct=row['correct']) for did, row in gold['dialogs'].items()]
    (directory / 'answers.csv').write_bytes(rehearsal.csv_bytes(['id', 'answer'], answers))
    (directory / 'verdicts.csv').write_bytes(rehearsal.csv_bytes(['id', 'verdict', 'correct'], verdicts))
    assert rehearsal.verify_gold(directory, gold)['qa_error'] == 5
    answers[0]['answer'] += '; итого99999 ₸'
    (directory / 'answers.csv').write_bytes(rehearsal.csv_bytes(['id', 'answer'], answers))
    with pytest.raises(AssertionError):
        rehearsal.verify_gold(directory, gold)


def stopped_seed(tmp_path):
    """Explicit transport fixture; no domain acceptance is asserted by this SQLite file."""
    source = tmp_path / 'stopped-source'
    source.mkdir()
    with closing(sqlite3.connect(source / 'glassflow.db')) as db:
        db.execute('CREATE TABLE transport_fixture (value TEXT)')
        db.execute("INSERT INTO transport_fixture VALUES ('unchanged')")
        db.commit()
    export = source / 'exports/source-run/accepted-export'
    export.mkdir(parents=True)
    (export / 'manifest.json').write_text(json.dumps(dict(run_id='source-run', status='ready',
        build_info=dict(source_digest='f' * 64, frozen=True))), encoding='utf-8')
    return source


def test_seed_preserves_source_bytes_and_export_tree_in_new_private_directory(tmp_path):
    source = stopped_seed(tmp_path)
    before = {p.relative_to(source): p.read_bytes() for p in source.rglob('*') if p.is_file()}
    target = tmp_path / 'new-rehearsal-store'
    report = rehearsal.seed_from_stopped(source, target, 'f' * 64)
    assert report['preserved_run_ids'] == ['source-run']
    assert {p.relative_to(target): p.read_bytes() for p in target.rglob('*') if p.is_file()} == before
    assert {p.relative_to(source): p.read_bytes() for p in source.rglob('*') if p.is_file()} == before
    with pytest.raises(ValueError, match='fresh destination'):
        rehearsal.seed_from_stopped(source, target, 'f' * 64)


def test_quick_check_of_stopped_wal_mode_never_creates_source_journal_files(tmp_path):
    source = stopped_seed(tmp_path)
    with closing(sqlite3.connect(source / 'glassflow.db')) as db:
        assert db.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
    before = {p.relative_to(source): p.read_bytes() for p in source.rglob('*') if p.is_file()}
    assert not (source / 'glassflow.db-wal').exists()
    rehearsal.seed_from_stopped(source, tmp_path / 'new-wal-seed', 'f' * 64)
    assert {p.relative_to(source): p.read_bytes() for p in source.rglob('*') if p.is_file()} == before
    assert not (source / 'glassflow.db-wal').exists()
    assert not (source / 'glassflow.db-shm').exists()


@pytest.mark.parametrize('marker', ['launch.json', 'pending-restore.json', 'glassflow.db-wal'])
def test_seed_refuses_running_host_recovery_or_uncheckpointed_wal(tmp_path, marker):
    source = stopped_seed(tmp_path)
    (source / marker).write_bytes(b'active')
    target = tmp_path / 'new-store'
    with pytest.raises(ValueError, match='Stop the seed host'):
        rehearsal.seed_from_stopped(source, target, 'f' * 64)
    assert not target.exists()


def test_seed_refuses_different_runtime_and_recursive_copy(tmp_path):
    source = stopped_seed(tmp_path)
    target = tmp_path / 'new-store'
    with pytest.raises(ValueError, match='exact native'):
        rehearsal.seed_from_stopped(source, target, 'e' * 64)
    assert not target.exists()
    with pytest.raises(ValueError, match='separate'):
        rehearsal.seed_from_stopped(source, source / 'recursive-copy', 'f' * 64)


@pytest.mark.parametrize('answer', [
    'Стекло: 8 000 ₸ за м². Для общей стоимости 3 деталей укажите длину и ширину с единицами.',
    'Для 3 деталей нужны размеры с единицами измерения.',
])
def test_dimensions_oracle_accepts_explicit_missing_fields_without_literal_synonym(answer):
    assert rehearsal.dimensions_clarification(answer, 3)


@pytest.mark.parametrize('answer', [
    'Для 3 деталей укажите товар.',
    'Укажите длину и ширину.',
    'Для 2 деталей укажите длину и ширину.',
    'Для 3 деталей укажите длину и ширину. Общая стоимость: 1 332 ₸.',
    'Размеры для 3 деталей не важны.',
    'Для 3 деталей нужны размеры. Итого 1 332 ₸.',
])
def test_dimensions_oracle_rejects_unanswered_fields_wrong_quantity_and_invented_total(answer):
    assert not rehearsal.dimensions_clarification(answer, 3)
