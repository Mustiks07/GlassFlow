"""Read-only checking of the actual uploaded contest ZIP; no extraction or execution."""

import hashlib
import io
import json
import re
import zipfile
from pathlib import PurePosixPath

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from glassflow.contracts.economics import EconomicInputs
from glassflow.contracts.release import ReleaseCheck, ReleaseCheckItem, ReleaseSourceCheck
from glassflow.core.artifact_safety import artifact_findings
from glassflow.core.errors import AppError
from glassflow.modules.platform.economics import serialized_result


def read_bundle(raw):
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
        infos = archive.infolist()
        if len(infos) > 10000 or sum(i.file_size for i in infos) > 200_000_000:
            raise ValueError("limits")
        names = [i.filename for i in infos if not i.is_dir()]
        if len({n.casefold() for n in names}) != len(names) or any(PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts or "\\" in n for n in names):
            raise ValueError("paths")
        # A single outer folder from ordinary Windows ZIP creation is allowed.
        prefix = names[0].split('/')[0] + '/' if names and all('/' in n and n.split('/')[0] == names[0].split('/')[0] for n in names) else ''
        files = {n.removeprefix(prefix): archive.read(n) for n in names}
    except (ValueError, OSError, RuntimeError, zipfile.BadZipFile):
        raise AppError(422, "RELEASE_ZIP_INVALID", "Нужен ZIP без повторных/опасных путей, до 10000 файлов и 200 МБ после распаковки.") from None
    return files


def check_bundle(raw, expected_manifest, public_facts=None, *, open_resolver=None,
                 open_manifest=None, open_public_facts=None):
    files = read_bundle(raw)
    unsafe = any(artifact_findings(name, content) for name, content in files.items())
    safety_item = ReleaseCheckItem(name="Безопасность комплекта", status="mismatch",
        message="Уберите локальные данные, секреты и личные пути из публичной копии комплекта.")
    if "release-descriptor.json" in files:
        result = check_two_sources(files, expected_manifest, public_facts,
                                   open_resolver=open_resolver, open_manifest=open_manifest,
                                   open_public_facts=open_public_facts)
        if unsafe:
            result.items.append(safety_item)
            result.files_coherent = False
        return result
    items = [safety_item] if unsafe else []

    def item(name, status, message):
        items.append(ReleaseCheckItem(name=name, status=status, message=message))

    if 'README.md' not in files:
        item('README', 'missing', 'Добавьте итоговую инструкцию с названием команды.')
    else:
        text = files['README.md'].decode('utf-8-sig', errors='replace')
        valid = 'Vtiposhniki' in text and 'TEAM_NAME_REQUIRED' not in text
        item('README', 'ready' if valid else 'mismatch', 'Инструкция и имя команды найдены.' if valid else 'Проверьте имя команды и незаполненные поля.')
        if public_facts is not None:
            from glassflow.modules.platform.public_facts import check_summary
            status, message = check_summary(text, public_facts)
            item('Публичные числа и их смысл', status, message)
    code = [n for n in files if n.startswith('code/')]
    secret = any(n.endswith('.env') or '_KEY.' in n or n.endswith(('.db', '.key')) for n in files)
    secret = secret or any(re.search(rb"sk-pl-[a-zA-Z0-9]{24,}|ghp_[a-zA-Z0-9]{24,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", raw) for raw in files.values())
    pinned = expected_manifest.get('build_info', {}).get('files', {})
    source_matches = bool(pinned) and all('code/' + n in files and hashlib.sha256(files['code/' + n]).hexdigest() == h for n, h in pinned.items())
    item('Исходный код', 'mismatch' if secret or (code and pinned and not source_matches) else 'ready' if code and source_matches else 'needs_review' if code else 'missing',
         'В архиве обнаружены запрещённые локальные файлы.' if secret else 'Исходники и production assets совпадают с хешами принятого прогона.' if source_matches else 'Добавьте исходники и production assets именно выбранной версии; хеши должны совпасть с паспортом.')
    try:
        manifest = json.loads(files['closed_run/manifest.json'])
        if not isinstance(manifest, dict):
            raise ValueError("manifest object")
        same = all(manifest.get(k) == expected_manifest.get(k) for k in ('run_id', 'input_hash', 'source_hashes', 'result_refs'))
        hashes = all(hashlib.sha256(files['buyers_top50.csv' if n == 'buyers_top50.csv' else 'closed_run/' + n]).hexdigest() == h
                     for n, h in expected_manifest['files'].items())
        item('CSV и версии прогона', 'ready' if same and hashes else 'mismatch',
             'Пять CSV и реестр побайтно соответствуют выбранному принятому результату.' if same and hashes else 'Файлы, входы или версии не совпадают с выбранным прогоном.')
    except (KeyError, ValueError, TypeError):
        item('CSV и версии прогона', 'missing', 'Нужны manifest и пять CSV в closed_run, buyers_top50.csv в корне.')
    try:
        report = json.loads(files['report-build.json'])
        evidence = json.loads(files['report-evidence.json'])
        if not isinstance(report, dict) or not isinstance(evidence, dict):
            raise ValueError("report objects")
        bound = evidence['manifest']['run_id'] == expected_manifest['run_id'] and evidence['manifest']['source_hashes'] == expected_manifest['source_hashes']
        for name, title in (('examples.pdf', 'Примеры PDF'), ('economics.pdf', 'Экономика PDF')):
            if name not in files:
                item(title, 'missing', 'Файл отсутствует.')
                continue
            ok = bound and hashlib.sha256(files[name]).hexdigest() == report.get('files', {}).get(name)
            reader = PdfReader(io.BytesIO(files[name]))
            if name == 'economics.pdf':
                if 'economic_projection' in evidence:
                    from glassflow.modules.platform.economic_projections import for_manifest
                    projection = for_manifest(evidence['economic_projection'], expected_manifest, public_facts)
                    text = reader.pages[0].extract_text().replace('\n', '') if len(reader.pages) == 1 else ''
                    ok = (ok and len(reader.pages) == 1 and report.get('economics_mode') == 'explicit_assumptions'
                          and report.get('economics') == projection.results.model_dump(mode='json')
                          and projection.result_hash in text and 'НЕ ИЗМЕРЕННЫЙ ЭФФЕКТ' in text)
                else:
                    inputs = EconomicInputs.model_validate(evidence['economics'])
                    ok = ok and len(reader.pages) == 1 and inputs.measurement_status == 'supplied_measurements'
                    ok = ok and report.get('economics') == serialized_result(inputs.model_dump(mode='json'))
            ok = ok and report.get('visual_review') == 'passed' and not evidence.get('synthetic')
            item(title, 'ready' if ok else 'mismatch', 'Хеши, версии и проверка документа согласованы.' if ok else 'Сверьте источники, расчёт, хеш PDF и отметку визуального просмотра.')
    except (KeyError, ValueError, TypeError, PyPdfError):
        for name, title in (('examples.pdf', 'Примеры PDF'), ('economics.pdf', 'Экономика PDF')):
            if not any(i.name == title for i in items):
                item(title, 'needs_review' if name in files else 'missing', 'Нужны сам PDF, report-build.json и report-evidence.json с проверяемым происхождением.')
    coherent = all(i.status == 'ready' for i in items)
    item('Закрытый набор и внешняя приёмка', 'needs_review',
         'Файлы не доказывают официальный закрытый прогон, человеческие измерения и самостоятельный запуск. Сценарная экономика отделена от измеренной. Live ИИ проверяется отдельно; публичный gateway не является обязательным условием локального показа.')
    return ReleaseCheck(run_id=expected_manifest['run_id'], items=items, files_coherent=coherent)


def check_two_sources(files, expected_manifest, public_facts=None, *, open_resolver=None,
                      open_manifest=None, open_public_facts=None):
    """OPEN reports and CONTEST CSV each retain their own strict accepted identity."""
    from glassflow.modules.platform.economic_projections import for_manifest
    from glassflow.modules.platform.public_facts import verify_identity
    from glassflow.modules.platform.release_sources import (
        check_scoped_summary,
        common_runtime,
        descriptor_from_files,
        manifest_for_source,
    )

    items, sources = [], []
    descriptor = None

    def item(name, status, message):
        items.append(ReleaseCheckItem(name=name, status=status, message=message))

    try:
        descriptor = descriptor_from_files(files)
        sources.append(ReleaseSourceCheck(role="open", scope="open",
                       run_id=descriptor.open_source.run_id,
                       export_id=descriptor.open_source.export_id, status="needs_review"))
        if descriptor.contest_source:
            sources.append(ReleaseSourceCheck(role="contest", scope=descriptor.contest_source.scope,
                           run_id=descriptor.contest_source.run_id,
                           export_id=descriptor.contest_source.export_id, status="needs_review"))
        if open_resolver is not None:
            open_manifest, open_public_facts = open_resolver(descriptor.open_source.run_id)
        if open_manifest is None:
            raise ValueError("OPEN must be checked against its independently accepted manifest")
        opened = manifest_for_source(files, descriptor.open_source, "open", open_manifest)
        sources[0].status = "ready"
        selected = None
        if descriptor.contest_source is not None:
            selected = manifest_for_source(files, descriptor.contest_source, "contest", expected_manifest)
            sources[1].status = "ready"
        common_runtime(descriptor, opened, selected)
        item("Источники OPEN и CONTEST", "ready", "Месяц для экономики и отдельный результат проверены по собственным принятым паспортам.")
        item("CSV и версии прогона", "ready" if selected else "missing",
             "CSV каждого источника проверены побайтно; роли не смешаны." if selected else
             "OPEN подготовлен; официальные входы и пять CLOSED CSV ещё не получены.")

        # Both sources must agree on the actual production source/assets. Source
        # code is never accepted merely because a descriptor claims its digest.
        pins = opened.get("build_info", {}).get("files", {})
        if not pins or (selected and pins != selected.get("build_info", {}).get("files", {})):
            raise ValueError("Runtime source file identities differ")
        if any("code/" + name not in files or hashlib.sha256(files["code/" + name]).hexdigest() != expected
               for name, expected in pins.items()):
            raise ValueError("Delivered runtime sources or production assets differ")
        forbidden = any(n.endswith((".env", ".db", ".sqlite", ".key")) or "_KEY." in n for n in files)
        forbidden = forbidden or any(re.search(
            rb"sk-pl-[a-zA-Z0-9]{24,}|ghp_[a-zA-Z0-9]{24,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", content)
            for content in files.values())
        if forbidden:
            raise ValueError("Forbidden local state or credential material in delivery")
        item("Исходный код", "ready", "Код и production assets обоих источников совпали с проверенной сборкой.")

        report = json.loads(files["report-build.json"])
        evidence = json.loads(files["report-evidence.json"])
        open_facts = verify_identity(open_public_facts or evidence["public_facts"], opened)
        text = files["README.md"].decode("utf-8-sig")
        if "Vtiposhniki" not in text or "TEAM_NAME_REQUIRED" in text:
            raise ValueError("Actual team README is required")
        check_scoped_summary(text, open_facts, "open")
        if selected:
            contest_facts = verify_identity(public_facts or evidence["contest_public_facts"], selected)
            check_scoped_summary(text, contest_facts, "contest")
        item("README", "ready", "Название команды и отдельные публичные числа источников сверены.")

        # The one-page economics always belongs to the OPEN month, never the
        # selected new contest inputs. for_manifest retains all original guards.
        economics = files["economics.pdf"]
        if hashlib.sha256(economics).hexdigest() != report["files"]["economics.pdf"]:
            raise ValueError("Economics PDF hash differs")
        reader = PdfReader(io.BytesIO(economics))
        if len(reader.pages) != 1:
            raise ValueError("Economics must have exactly one page")
        if "economic_projection" in evidence:
            projection = for_manifest(evidence["economic_projection"], opened, open_facts)
            pdf_text = reader.pages[0].extract_text().replace("\n", "")
            if (report.get("economics_mode") != "explicit_assumptions"
                    or report.get("economics") != projection.results.model_dump(mode="json")
                    or projection.result_hash not in pdf_text or "НЕ ИЗМЕРЕННЫЙ ЭФФЕКТ" not in pdf_text):
                raise ValueError("Scenario economics meaning or arithmetic differs")
        else:
            inputs = EconomicInputs.model_validate(evidence["economics"])
            if (inputs.measurement_status != "supplied_measurements"
                    or report.get("economics") != serialized_result(inputs.model_dump(mode="json"))
                    or evidence["manifest"] != opened):
                raise ValueError("Measured economics requires its OPEN source and actual measurements")
        item("Экономика PDF", "ready", "Одностраничная экономика привязана к OPEN и собственной базе сравнения.")

        examples = files["examples.pdf"]
        examples_manifest = opened if descriptor.examples_source == "open" else selected
        if (hashlib.sha256(examples).hexdigest() != report["files"]["examples.pdf"]
                or report.get("examples", {}).get("run_id") != examples_manifest["run_id"]
                or evidence.get("manifest") != examples_manifest
                or not PdfReader(io.BytesIO(examples)).pages
                or report.get("visual_review") != "passed" or evidence.get("synthetic")):
            raise ValueError("Examples require their declared source, exact PDF and visual review")
        item("Примеры PDF", "ready", "Примеры сохранили свой явно указанный источник и проверенные байты.")
    except AppError as exc:
        if exc.status >= 500:
            raise
        item("Принятый источник OPEN", "mismatch",
             "Открытый прогон не найден или его принятый комплект не прошёл проверку целостности.")
    except (KeyError, ValueError, TypeError, PyPdfError):
        # Do not expose filesystem/provider values from an untrusted archive.
        item("Согласованность поставки", "mismatch", "Проверьте роли источников, принятые версии, файлы и источники PDF.")
    for source in sources:
        if source.status == "needs_review":
            source.status = "mismatch"
    coherent = bool(items) and all(i.status == "ready" for i in items)
    item("Закрытый набор и внешняя приёмка", "needs_review",
         "Согласованность файлов не подтверждает получение официальных входов, время создания на Диске, измерения людей или подачу проекта.")
    return ReleaseCheck(run_id=expected_manifest["run_id"], descriptor=descriptor,
                        sources=sources, items=items, files_coherent=coherent)
