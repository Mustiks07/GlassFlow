# NEXT_INDEPENDENT — checkpoint 1

28 ноября 2026. Ветка `codex/next-independent`, база `ef2c24a` / продуктовый `main e2694e9`. Работа ограничена независимыми входами, runner и доказательствами; app-код не менялся.

- До runtime заморожены новые 30 assistant + 8 QA + 12 physical/workflow + 1 small exact oracle, время/manifest в `docs/release/next-stage/independent/freeze-manifest.json`.
- Настоящий импорт/HTTP/временная SQLite: 30/30 assistant, 8/8 QA; deterministic 30, model calls 0. Три policy-ответа просмотрены вручную по тексту. F0 два случая FAIL, переполнение в четыре раза и доступный ребёнок с неизвестной геометрией.
- Раскрытая часть опубликована как regression replay pack; новые workflow/proof определения остаются локально скрыты до готовности API. Остальные случаи not_run.
- Команды: `python tests/next_acceptance/freeze_exam.py` (до перемещения генератора в приватный `.qa`); `Genezis/.venv/Scripts/python.exe tests/next_acceptance/run_frozen_http.py`; `Genezis/.venv/Scripts/ruff.exe check tests/next_acceptance` — PASS.
- Первый запуск runner требовал добавить обязательный Idempotency-Key при working-copy; после поправки harness полный прогон прошёл до отчёта. Требования к продукту не ослаблялись.
- Доказательства и ограничения: `docs/release/next-stage/independent/README.md`, `baseline-http.json`; это не browser/EXE/live/human acceptance.
- Следующий шаг: независимая проверка F0 на commit C2 по поручению интегратора; затем незнакомые API-сценарии восстановления/исполнения/сертификатов.

## Checkpoint 2 — 411eac0

Принят интеграционный `411eac00d6b4fc4caeed62cc470e8d3fb882bc1f`. Новые независимые HTTP/SQLite и математические проверки: **7 PASS / 1 FAIL**, Ruff PASS. Обнаружен D4 transport retry: идентичный PUT уточнения с тем же ключом после успеха отвечает VERSION_CONFLICT вместо replay. Ошибка сразу передана интегратору; приложение не исправлялось. Два поколения выходов, concurrency/restart, held handed-over consumption, NEW inspection/semantic receipt и три tiny exact oracle проходят. Полное основание и ограничения: `docs/release/next-stage/independent/WORKFLOW_REVIEW_411eac0.md`, `workflows-411eac0.xml`. Следующий шаг — дополнительные независимые HTTP certificates/intent retry и повтор после исправлений.

Дополнительная проверка этого же app SHA: расширенный набор 9 PASS / 1 FAIL (тот же D4), плюс отдельный shutdown/reopen PASS. Всего 11 уникальных cases: 10 PASS / 1 FAIL; вложенные прогоны не суммируются. Настоящий HTTP certificate проверен до/после reserve/consume; typed intent cancel/explicit-retry и чужой резерв до apply проходят. Проверены rollback частичной записи выходов и закрытие lifespan перед новым приложением. D1/CutProgram и abrupt process kill по-прежнему не выполнены. Доказательства XML и подробный review обновлены. Следующий шаг — получить исправление D4 и D1/D3 API, повторить независимые случаи.

## Checkpoint 3 — e296d53

Принят `e296d53c618f89d8a5699eb20d76018755bbd352`, app-правок нет. Семь новых независимых D1/D3/model-boundary cases: **4 PASS / 3 FAIL**, плюс прежний D4 clarification same-key replay теперь **PASS** (XML сохранён). Обнаружены R1 recovery measurement after partial не создаёт observation/hold; R2 конфликтующий output ID принимается до irreversible cuts и блокирует U06 после них; R3 complete valid incumbent после running cancel/reopen сохраняется только в job JSON, domain scenario GET404. Все три сразу переданы root. Full review: `SCENARIO_PRODUCTION_REVIEW_e296d53.md`. Сценарии/KB-head rollback/owners/history/current feasibility, explicit kerf/replay/tamper, partial newref/release protection/list/U06 и scripted untrusted proposal boundaries проходят. Теперь исходные неизвестные protocol definitions раскрыты; точные байты freeze доступны в `freeze-original-inputs.json`. Remaining process kill/browser/EXE/human/live95 не объявлены PASS. Следующий шаг — исправления R1–R3 и независимый повтор. Слот освобождён для timed H1 quiet window.

Дополнительно по поручению root два U06 concerns оба подтверждены runtime FAIL: равная площадь при другой форме проходит без discrepancy_reason; корзина actual использует один из двух резервов, но confirm списывает оба. Тесты `test_independent_material_use_risks.py`, подробности `U06_REVIEW_e296d53.md`. Ранний отказ несогласованного execution также является допустимой безопасной защитой. App-код не исправлялся, root уведомлён немедленно. Следующий шаг — получить соответствующие fixes; далее независимый повтор. Слот/CPU освобождены.

## Checkpoint 4 — 5eceaa1

Чистый backend `5eceaa167b5975c905054a924f404a6a0e76b120`: четыре выбранные regression cases PASS (D2 partial observation, оба U06, running cancel/reopen). Уточнён concurrency oracle отмены: terminal checkpoint сравнивается с атомарным ответом POST cancel, а не с более ранним GET; все наблюдённые sealed scenario после reopen обязаны целиком совпасть с исходными объектами. Полный equality дополнительно проверен PASS, отдельный XML не прибавляется к четырём уникальным исправлениям. Обоснование и результаты `CANCEL_AND_U06_RECHECK_5eceaa1.md`. Исторические FAIL сохранены. App-код не менялся. Следующий шаг — admission/legacy alias/pending-ID race после SHA C2.

## Checkpoint 5 — cce5b1e

Merged identity fix 4beeffea; объединённый backend `cce5b1ec0615ed7536b7a5d1adfeb076760c82d0`. Одним независимым запуском пять найденных дефектов + два новых identity cases: **7 PASS**, Ruff PASS, `five-fixes-and-identities-cce5b1e.xml`. Pending-ID race, запрет кражи метки обычным add, stale/foreign parent/index/dataset, retired claims, metadata-only alias после первого реза и явно seeded legacy correction до успешного U06 проверены. Геометрия/прогресс/immutable JSON не переписываются. Ранние три identity cases входят в семь и не прибавляются. Новых дефектов нет. Root556c917 отличается ещё четырьмя усиливающими guard строками U06; они статически просмотрены, XML относится к cce5b1e. Подробности `IDENTITY_AND_FIVE_FIXES_RECHECK_cce5b1e.md`. Следующий шаг — финальный root acceptance/quiet H1; app-код не менялся, слот/CPU освобождены.

## Checkpoint 6 — независимое H1 ревью

Принят опубликованный research fbd2d278. Без запуска solver/benchmark собственным кодом пересчитаны 18 retained layouts, метрики, девять pair thresholds, источники/входы/hash и побайтное соответствие 20 JSON. Результат: 0 ошибок, memory warning 3 584 000 bytes; **0 wins/7 ties/2 losses, median0, NO_PROMOTION** подтверждён. Production solver.py и 12 прочих frozen файлов совпадают с freeze56ad6aa/run0a337a7. 11 deadline/7 natural не смешаны; memory ceiling не hard limit. В доступной истории одна серия, удалённых результатов нет; отсутствие незаписанных внешних запусков не утверждается. Авторский verification.json не перезаписывался. Документы `H1_INDEPENDENT_REVIEW.md`, `H1_INDEPENDENT_RECALCULATION.json`; Ruff PASS. Следующий шаг — получить финальный source для независимого просмотра артефактов. App-код не менялся.

## Checkpoint 7 — static review a7bafdb

Read-only просмотр точного frozen candidate `a7bafdb55c37ad47ebd141c403c5e7e79c72aace`: core persistIncumbents, Recovery inspect-retract, U06 four guards, output identities, scoped JobPanel cancel/C1 state, verify_physical_native/prepare_next_stage_reports и scenario assumptions. Подтверждённых новых опасных ошибок не обнаружено; приложение/артефакты не менялись, solver/live/native не запускались. Actual TCP runtime не назван human fabrication; labour/sales исключены и scenario money не назван company profit. Сфокусированные границы и оставшаяся runtime/visual приёмка: `FINAL_SOURCE_STATIC_REVIEW_a7bafdb.md`. Следующий шаг — независимый просмотр созданных финальных артефактов после сборки и series.

## Checkpoint 8 — read-only artifact review runtime92

До START final600 quiet window прочитаны root physical(v1/r2), smoke, protocol и завершившиеся browser reports. EXE3970e6a2…, digest81f440ab…, все196source/assets, дваcanonicalreceipt hashes, backupSHA/read-only integrity/progress, parent-child balances и41browser counters подтверждены. Собственные JSON/Markdown отдельно, root artifacts не менялись; native/solver/live/browser не запускались. R2 временные snapshots consumed/available разделены; human fabrication/clean machine/power loss не приняты. Linux CI обнаружил race completed-before-cancel: подготовлен controlled test-only real-incumbent gate; completed какPASS не разрешён. Gate пока not_run до RESUME, root600 quiet window соблюдается. Следующий шаг — targeted test после RESUME и финальные600/CSV/PDF/поставка.

## Checkpoint 9 — RESUME focused cancel

После явного RESUME принят final source92; merge7011b305. Gated running-cancel focused test PASS, Ruff `tests/next_acceptance` PASS; XML `gated-cancel-final-source92.xml`. Настоящие solve/validator/pipe/hook/SQLite/REST используются, controlled scheduling не выдан за performance/native/human proof. Completed по-прежнему не разрешён. Следующий шаг — root merge/CI и независимый пересчёт final-series/просмотр PDF; фактическая длительность нового extended run по root477.578с при requested600с, не заявлять600 фактических секунд.
