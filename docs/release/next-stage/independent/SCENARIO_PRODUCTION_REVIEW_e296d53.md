# Независимая волна: сценарии, производство, предложения модели

Проверенный app SHA: `e296d53c618f89d8a5699eb20d76018755bbd352`. Продукт не редактировался. Настоящие импорт/HTTP/SQLite/durable workers, изменённые ID/прайс/размеры. Для model boundary использован явно scripted provider, не настоящий live вызов.

Первоначальные неизвестные D1/D3 протоколы заморожены до исправлений, manifest `569532bc3a556af6b8ef12401e6b40b9f80c475c4003af0024c4268fb6fbabae`. Теперь после runtime проверки раскрыты все исходные определения; точные CRLF-байты исходных exam/KB/manifest хранятся как base64 в `freeze-original-inputs.json`, SHA256 каждого проверен. После этого раскрытия набор является регрессией; новый слепой экзамен потребует новых случаев.

## Результаты

Семь новых независимых cases выполнены отдельными bounded pytest запусками: **4 PASS / 3 FAIL**. Дополнительно прежний D4 same-key clarification case на этом SHA **PASS**, XML `clarification-replay-e296d53.xml`: исправление replay независимо подтверждено. Это не полный повтор всех прежних suites. Ruff PASS.

| Независимый сценарий | Результат |
|---|---|
| Три полных альтернативы, preview без резерва, подтверждение владельцем | PASS |
| Чужой owner при изменении активного обязательства | PASS: COMMITMENT_OWNER_CHANGED |
| Исторический план после нового замера, новый feasible baseline | PASS: reference сохранён отдельно, `reference_is_current_feasible=false`, история не выдана за текущую раскладку |
| Активный KB-head: изменение и rollback к уже существующим исходным байтам | PASS: старый сценарий stale, подтверждение блокируется |
| Сохранённый completed job после cancel/reopen, scenario list | PASS: завершённый результат не потерян; это отдельный случай от running cancel ниже |
| CutProgram: явно введён kerf=2, replay и подмена координаты/профиля | PASS: модель потерь основана на профиле; tamper отвергается |
| Partial → новый execution ref / прямое освобождение | PASS: оба обхода блокируются |
| GET execution list через новый app instance после partial | PASS: in_progress и счётчик фактических резов доступны |
| Завершение всех операций → U06 → дочерний материал → replay U06 | PASS: available подтверждённый ребёнок и один расход |
| Scripted proposal с чужим owner/KB, затем пять подмен create body | PASS: invalid_declaration/fallback, без складских эффектов и без созданного плана |
| Recovery measurement после фактического первого реза | **FAIL**, дефект R1 |
| Известный конфликт ID будущего ребёнка до резов | **FAIL**, дефект R2 |
| Running cancel с опубликованным допустимым scenario → реальный close/reopen | **FAIL**, дефект R3 |

Строки таблицы — проверки внутри pytest cases, их нельзя считать дополнительными уникальными E2E. Нет оснований объявлять browser/EXE/human или live95 PASS. Scripted proposal проверяет границу недоверенной модели, а не качество провайдера; текущую live-приёмку этот отчёт не улучшает.

## R1 — наблюдение о новом замере нельзя зарегистрировать после первого реза

Через настоящую цепочку order/reserve/handover → execution → production(kerf2) → progress=1 выполнить:

```text
POST /api/v1/recovery/events
event_kind=measurement, remnant_id=NX-R73, expected_remnant_version=<current>
dimensions={length_mm:30,width_mm:20}, human_confirmed=true
operator=exam-warehouse, note=New actual measurement discovered after first cut
```

Фактически **409 PHYSICAL_EXECUTION_STARTED** с сообщением «После начала резов замер регистрируется событием восстановления; геометрия истории неизменна». Это и есть маршрут recovery event, куда направляет сообщение. Наблюдение не сохраняется и hold не создаётся. Причина: recovery.create напрямую вызывает update_measurement, а тот запрещает менять геометрию начатого исполнения.

Нужно сохранить наблюдение и защитный hold без переписывания исторической геометрии/резерва; дальнейшее разрешение — явное, с физическими ограничениями. Ожидание теста не предлагает молча перемерить начатый кусок. Регрессия: `test_D2_observed_measurement_after_partial_program_is_recordable_without_rewriting_geometry`.

## R2 — до необратимых резов принимается заведомо конфликтующий ID выхода

В production attachment задать ребёнку `remnant_id=NX-R73`, уже существующий ID самого родителя. Геометрия — настоящий свободный лист программы, не пересечение и не превышение площади.

Attachment возвращает **200** и создаёт immutable derived execution. После подтверждения всех операций `/material-use` возвращает **409 DUPLICATE_REMNANT_ID**. Транзакция корректно откатывает расход/ledger, confirmation_count остаётся 0, но output set теперь нельзя исправить и новый execution ref блокируется начатой физической историей. Известный до резов конфликт превращается в невозможность закончить учёт уже выполненного.

Нужна проверка существующих/повторяющихся ID во всех output sets на attach/preflight до irreversible progress. Саму атомарность/неизменяемость ослаблять нельзя. Регрессия: `test_D3_known_conflicting_output_identity_is_rejected_before_irreversible_cuts`.

## R3 — валидный scenario после running cancel остаётся только JSON внутри job

Новый малый набор: один исходный кусок 857×613 мм, 36 новых деталей clear-4, размеры `(171+i)×(149+i)`, новые ID. Actual durable scenario job: 6 секунд, 1 worker, три стратегии; это bounded функциональная проверка, не сравнительный benchmark.

1. Дождаться `state=running` и опубликованного полного `last_valid_result.scenario`.
2. POST `/jobs/{id}/cancel`; дождаться `state=cancelled`.
3. Полностью закрыть lifespan первого приложения и открыть ту же SQLite заново.
4. GET job сохраняет исходный valid scenario JSON.
5. GET `/cutting/scenarios/{scenario_id}?dataset_id=...` → **404 NOT_FOUND**.

Coordinator сохраняет incumbent в job, но result hook не выполняется при cancel_requested. Сценарий не попадает в domain repository и недоступен для обычного просмотра/выбора/подтверждения. Сохранённый JSON не равен доступному пользователю принятому результату. Нужна безопасная явная публикация/восстановление проверенного incumbent с повторной проверкой pinned snapshot; queued cancel без найденного результата не должен превращаться в успех.

Регрессия: `test_D1_running_cancel_keeps_published_valid_scenario_accessible_after_reopen`. Окно running cancel реально наблюдалось, а не подменялось отменой уже завершённой задачи.

## Команды и следующий шаг

```powershell
$env:PYTHONPATH="$PWD/backend"
Genezis/.venv/Scripts/python.exe -m pytest tests/next_acceptance/test_independent_scenarios_production.py -q --tb=short
Genezis/.venv/Scripts/python.exe -m pytest tests/next_acceptance/test_independent_scenarios_production.py -k 'known_conflicting or untrusted_scripted' -q --tb=short
Genezis/.venv/Scripts/python.exe -m pytest tests/next_acceptance/test_independent_scenarios_production.py -k running_cancel -q --tb=short
Genezis/.venv/Scripts/python.exe -m pytest tests/next_acceptance/test_independent_workflows.py -k same_transport -q --junitxml=docs/release/next-stage/independent/clarification-replay-e296d53.xml
Genezis/.venv/Scripts/ruff.exe check tests/next_acceptance
```

Первые четыре случая первоначально дали 3 PASS/1 FAIL R1; следующие два дали 1 PASS/1 FAIL R2; running cancel дал FAIL R3. Отдельная уточняющая проверка R2 провела весь путь до U06/rollback и подтвердила причину. Все три ошибки сразу переданы интегратору. После исправлений повторить эти регрессии, затем проверить plan-commit обход partial, аварийный process kill, atomic rollback при отказе записи outputs и полноценные browser/EXE цепочки. Слот и CPU освобождаются для согласованного H1 quiet-window benchmark.
