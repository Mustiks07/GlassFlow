# Следующий этап C3 — интеллект / D4

28 ноября 2026, Asia/Qyzylorda. Ветка codex/next-intelligence, worktree GlassFlow-next-intelligence. База edfbc413e3bfea08e98fd5f485757b15a2303bc4, включает актуальный main e2694e9 и единый план. Main не изменялся, push не выполнялся.

## Первый checkpoint

- Реализован versioned typed IntentPlan через существующий intelligence router, общие ObjectRow/audit/idempotency и canonical basket/C2/CRM adapters.
- Разбор → уточнения отдельных строк → Pricing → human preview/confirm → общая корзина → durable joint-selection job → bind/confirm/reserve → warehouse-check/handover → optional local reminder. Goal определяет последний шаг, каждый эффект явный.
- План не умеет произвольные команды/URL/SQL/code/shell; не отправляет сообщения/закупки/платежи и не подтверждает физический расход. KB/data injection не является командой.
- Сохранены price subject/unit/revision guards. Quote preparation выделено без записи; drafts сохраняются в транзакции плана. Confirm quote может использовать caller session: rollback не оставляет частичное подтверждение цен/корзины.
- Origin текущего planner deterministic_typed_plan,0 model calls; локальный план не объявляется live AI.
- Разбор/цены вне write transaction. Долгий joint solve работает в прежнем coordinator. Короткое применение повторно проверяет customer/operator/versions/KB/quote и canonical stock rules.
- Python DTO/API: docs/ai/INTENT_PLANS.md. Общую OpenAPI/TS схему интегратор перегенерирует из объединённого Python.

## Проверки

- `uv sync --locked --all-groups`: PASS.
- `uv run pytest tests/intelligence/test_intent_plans_runtime.py -q`:3 PASS (реальные HTTP/import/C2/C3/SQLite, не browser/live/human).
- `uv run pytest tests/intelligence -q`:435 PASS,3 прежних SKIP; collect-only подтверждает438 тестов.
- `uv run ruff check backend/glassflow/modules/intelligence backend/glassflow/contracts/intelligence.py tests/intelligence/test_intent_plans_runtime.py`: PASS.
- Начальные ошибки тестовых query-аргументов и учёт calculated/preliminary quote исправлены, критерии цены/confirmed status не ослаблены: подтверждение идёт через canonical quote confirmation с human confirmation.

## Live отдельно

Ключ не отсутствует: предоставленная пользователем официальная group-страница BasisWeb имеет RAM-only credential и публичный guide, подтверждающий pinned chat/completions endpoint. Secret не выведен/не сохранён в git/log/client/EXE. Free_only + explicit included quota, paid_enabled=false.

Свежий bounded preflight: gpt-6-luna —1 реальный вызов,2406ms; gpt-6.1-terra —1,2656ms; returned model exact; retries0. Evidence docs/ai/evidence/next-stage/bounded-preflight.json. Это доступность, не качество.

Critical LUNA завершён:12 задач,41 реальный model call,0 provider errors,70097 input/2096 output/204 thought tokens.5llm_tools/7fallback/0cache. Строго4/11 online=36,36%,6 verifier rejections: **FAIL**, live не принят. Показанные ответы11/12 автоматически корректны,0 неподтверждённых фактов; E054 — строгая формулировка при вручную совпадающем смысле, raw FAIL сохранён. Прежние verifier guards не ослаблены. Triage и факты: docs/ai/evidence/next-stage/LIVE_REVIEW.md. Активных запросов провайдеру после прогона нет; paid выключен.

## Второй checkpoint

Добавлен явный retry_failed для cancelled/failed/interrupted joint job, история прежних job IDs и отсутствие нового резерва. Новый естественный запрос выявил ограничение quantity extraction: «2 обычных прозрачных стекла» пропускало количество. Добавлены ограниченные описательные прилагательные между числом и изделием; знак/дробь/ноль сохраняются и отвергаются прежним валидатором. Новые regression12/12 (5реальныхHTTP/D4 +7NLU) PASS; есть injection-fragment, настоящий cancel→explicitretry и цена3976 для2изделий. Полный suite435PASS/3SKIP относится к первому checkpoint; итоговый общий прогон нового состояния выполняет интегратор.

`uv run pytest tests/intelligence/test_audit_numeric_boundaries.py tests/intelligence/test_verifier_completeness.py tests/intelligence/test_audit_choices.py -q`:58 PASS. Ruff для всех intelligence modules/DTO и новых тестов PASS. Новые проверки не ослабляют C3-F5, negative/quantity/units и предыдущие clarification guards.

## Осталось и следующий шаг

Подключить D1 compare/choose canonical scenarios после C2 API checkpoint и независимого ревью; затем конкретные исправления по hidden workflow. Интеграционные C1 browser/EXE и hidden acceptance ещё not_run. Предложения по улучшению model path перечислены в LIVE_REVIEW; будущие эксперименты не считаются выполненными. Старый disclosed149/149 и независимые baseline30/30+QA8/8 не являются live приёмкой.
