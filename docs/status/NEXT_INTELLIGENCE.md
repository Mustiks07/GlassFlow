# Следующий этап C3 — интеллект / D4

28 ноября 2026, Asia/Qyzylorda. Ветка codex/next-intelligence, worktree GlassFlow-next-intelligence. База edfbc413e3bfea08e98fd5f485757b15a2303bc4, включает актуальный main e2694e9 и единый план. Main не изменялся, push не выполнялся.

Актуальный backend/runtime C3 wave3:6d373e41401fd680a24a14ea3c232e788ae656b3. Подключены D1 варианты, проверяемый model-assisted proposal, UI helper и scoped catalog identity. Старые checkpoints ниже описывают свои версии. Полный intelligence463PASS/3SKIP; v11 Terra11/12=91,67%FAIL при≥95%, один безопасныйfallback. Два новых кода реально проверены model-tools путём. Все provider requests завершены; независимая общая/browser/EXE/live приёмка отдельная.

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

## Следующий шаг после первого checkpoint (история)

Подключить D1 compare/choose canonical scenarios после C2 API checkpoint и независимого ревью; затем конкретные исправления по hidden workflow. Интеграционные C1 browser/EXE и hidden acceptance ещё not_run. Предложения по улучшению model path перечислены в LIVE_REVIEW; будущие эксперименты не считаются выполненными. Старый disclosed149/149 и независимые baseline30/30+QA8/8 не являются live приёмкой.

## Wave2 после интеграции 5c4afe8

Актуальная общая база 5c4afe88f2124c14cf758f826b87abc39fc78790 fast-forward включена без потери root/C2/C1/independent fixes. D4 теперь использует public C2 сценарии: compare_variants job→два полных варианта одного snapshot→choose_variant с явными версиями→новый canonical cut_selection→bind/confirm/reserve. Реальный HTTP/import/SQLite тест прошёл, выбор не резервирует автоматически; ошибки piece versions блокируются.

Добавлен model-assisted proposal API через существующий ResilientClient и строгий ToolSpec. Он допускает лишь bounded goal/refs/steps, не команды/прямые mutations; deterministic/fallback проходит тот же граф. Применение proposal_ref проверяет customer/operator/request/KB. Реальный BasisWeb gpt-6.1-terra вызов: origin=model,1 call,553 input/64 output; plan origin=model_assisted_typed_plan,0 reserves. Evidence real-intent-proposal.json. Прямое исполнение остаётся доменным, это не свободный «чистый LLM ответ» и не quality PASS.

Тесты proposal3/3 PASS (scripted provider boundary, явно не live); targeted D4+ai_resilience+live_acceptance37 PASS, включая новый D1 сквозной путь. PROMPT v9 усилен по конкретным сбоям v8: краткий catalog→quote→submit и отсутствие перефразирования signed commercial refs. Renderer каталожной reference теперь выводит ₸/м²/лист/шт. человечески, без enum per_m2 и без неверного «10000 м²». F5 verifier/evaluator не ослаблены. Ограниченное повторное сравнение live — следующим checkpoint, ещё не PASS.

v9 comparison завершён: LUNA2/12,TERRA7/12 до timeout breaker, остальныеnot_run; обаFAIL, debit110962. Выявлен недостаток полноты model final, закрытый v10 current-domain-context + required canonical quote + final completeness gate.4 targeted completion/input-binding PASS. Это не расслабление проверок или изменение frozen ожиданий.

По явному разрешению root добавлен изолированный apps/web/src/features/workplace/IntentProposalPanel.tsx и3 UI unit tests. Props переданы C1, его IntentPlanPanel не менялся. Model opt-in defaultfalse; model/deterministic/fallback различаются, изменённый customer/operator/request блокирует adoption, сам компонент не вызывает reserve/consume. Frontend32 unit PASS, typecheckPASS. Присоединение к C1 экрану и настоящийbrowser ещё отдельно.

## Завершение wave2 и передача на независимое ревью

- Backend snapshot3f44de7: `uv run pytest tests/intelligence -o addopts='' -q --junitxml=.qa/intelligence-wave2.xml` →451PASS/3прежнихSKIP за207,65с. Ruff PASS. Полный XML остаётся в локальном .qa, итоговые факты здесь.
- Последний изолированный UI компонент добавляет явное получение нового предложения с новым idempotency key после смены KB/восстановления модели; обычный транспортный retry использует старый ключ. Это не автоматический новый model call. Parent/C1 подключают компонент к своему экрану.
- v10 live: LUNA28calls0errors,9/12strict,2fallback;Terra28calls0errors,11/12strict,0fallback. E054 не сообщает явно об отсутствии артикула, rawFAIL сохранён.0unsupportedshown,0cache. Подробный triage в LIVE_REVIEW, JSON привязан к3f44de7.
- Дополнительный debit upper bound237415≤1млн (comparison counters234796 +proposal≤2619); paid false. Provider sessions закончены. Evidence secret scan без ключей.
- Следующий шаг root: независимые D4/modelproposal/D1/race/restore проверки, C1 integration/browser/EXE. Дальнейшие AI изменения только по конкретному неполному absent-catalog факту и независимому протоколу;≥95 не объявлять по этой regression.

## Wave3 — точный absent-catalog факт по отдельному поручению root

После сохранения immutable v10 evidence в90d5e8a root поручил закрыть предметную неполноту отсутствующего артикула. Добавлены CatalogIdentityResult/API/read-only tool и общий exact lookup. Неточный текст не объявляется отсутствием; opaque поля/правила→unresolved; явное отрицательное правило против реального product→conflict; существующая модель без цены→present_price_unknown. Все выводы привязаны к полной текущей KB/индексу/evidence, не к списку известных ответов. Наличие на физическом складе не утверждается.

Default hybrid показывает доказанный локальный факт; ai_first должен включить signed identity reference. Несостоявшийся полный ответ учитывается как verifier rejection, а не исчезает из online знаменателя; цена другого SKU остаётся запрещена. Критерии frozen/verifier не менялись. Позднее появившийся в изменённой KB priced model передаётся обычному Pricing, не старому manager-only правилу.

Проверки:12 новых identity PASS (включая настоящий HTTP/SQLite KB upload/stale и неизменность исходных байтов);94 targeted прежних catalog/local/unknown-identity/live-acceptance PASS на этапе до последней добавочной ветки priced model. Эта ветка покрыта последним12-case запуском. Ruff PASS. Общий final suite и bounded real provider probe/regression — следующим checkpoint; v10 numbers не переписаны.

## Завершение wave3

`uv run pytest tests/intelligence -o addopts='' -q --junitxml=.qa/intelligence-v11.xml`:463PASS/3прежнихSKIP,209,45с, runtime6d373e4. Ruff и generated contracts проверены. Исходники кейса/KB на диске не менялись; revision в тесте только рабочая копия через API.

Первый provider probe завершился timeout и breaker, честный fallback. После cooldown Terra12-case regression:28calls0providererrors,11model_tools/1fallback/0cache, strict11/12FAIL. E054 закрыт полным typed отсутствием. E038 по-прежнему F5-rejected commercial paraphrase, исправление не объявлено; fallback не считается модельным успехом. Два новых кода ZX9472/QL2067 после восстановления:3 реальных calls0errors, оба model_tools с полной проверенной KB identity.

Cumulative additional quota upper bound429905≤1млн, paidfalse, keys не сохранены. Все provider sessions завершены. Новые запросы после этого checkpoint не выполняются. Detailed evidence/triage в LIVE_REVIEW и v11-budget.json. На независимую приёмку передаются код6d373e4 и неизменённые frozen критерии; пользовательская live приёмка≥95 пока не получена.
