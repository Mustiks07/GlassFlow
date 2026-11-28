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
