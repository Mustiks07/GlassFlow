# D4: типизированный рабочий план

План не выполняет произвольный текст. Слова запроса и KB остаются данными. Цены вычисляет общий Pricing, склад и совместную геометрию — C2, состояния корзины — canonical platform service. Новая БД/очередь/резерв не создаются.

## API

- `POST /assistant/intent-plans`: dataset_id, customer_ref, operator, request_text; goal = prepare_offer/reserve/handover; optional lines и reminder.
- `GET /assistant/intent-plans?dataset_id=...`, `GET /assistant/intent-plans/{id}?dataset_id=...`.
- `PUT /assistant/intent-plans/{id}/lines/{line_id}`: expected_version, customer_ref/operator, text и QuoteRequest. Уточняется одна строка, остальные расчёты не подменяются.
- `POST /assistant/intent-plans/{id}/preview`: expected_version, customer_ref/operator. Повторная проверка фактов/задания, без резерва или расхода.
- `POST /assistant/intent-plans/{id}/confirm`: те же поля + step_id, human_confirmed, expected_basket_version и note. Только шаг из сохранённого графа. Для mutations нужен Idempotency-Key.

Если joint-selection job failed/cancelled/interrupted, preview показывает error и прежние успешные шаги. Только явный confirm того же шага с `retry_failed=true` ставит новый job; предыдущие job IDs сохраняются. Автоматического повтора и повторного резерва нет.

Схема Python DTO в `contracts/intelligence.py` — источник истины. Нет свободного имени команды, SQL/code/shell/URL или поля прямого изменения склада.

## Связанный процесс

Разбор строк → уточнения → проверенные предварительные расчёты → явное подтверждение цен и создание общей корзины → durable basket.selection job → привязка совместного плана → подтверждение корзины → атомарный резерв → личная проверка склада → передача в работу. Последние шаги включаются согласно цели. Дополнительное напоминание является локальным черновиком исходному клиенту с настоящими source_app_ids; внешняя отправка отсутствует.

План содержит зависимости шагов, missing facts, expected effects, результаты, версии KB/quotes/basket/remnants. Частичный процесс хранится в существующем ObjectRow и audit; сервис после перезапуска читает его из общей SQLite. Writer короткий: разбор и Pricing выполняются до него. Quote draft сохраняется вместе с планом; canonical quote confirmation поддерживает caller session, поэтому создание корзины и подтверждение её цен откатываются атомарно.

Применение требует исходных customer/operator, expected plan/basket versions, актуальных KB и quote revisions. Совместная геометрия/резерв проходят прежние guards. Повтор с тем же ключом возвращает прежний результат, завершённый шаг с актуальной версией и новым ключом не повторяет effects. До human confirmation нет резерва/расхода. План никогда сам не подтверждает физический расход.

Исполнение графа типизированное, model_call_count=0: модель не исполняет действия. При прямом создании planner имеет origin=deterministic_typed_plan. Существующие model-first/hybrid ответы измеряются отдельно.

## Полные варианты D1

`compare_variants=true` добавляет после joint_selection шаг compare_variants: canonical cutting.scenarios job для max_area/whole_orders на одном снимке. Никаких отдельных независимых кандидатов, выдаваемых за совместную раскладку. `IntentPlan.decision_scenario` содержит полные планы/дельты/proof scope. Следующий шаг choose_variant требует candidate_id, expected_scenario_version и expected_remnant_versions всех используемых кусков. Canonical confirm создаёт новый cut_selection без резерва; затем обычный bind/confirm/reserve использует именно его. Если оба подхода нашли одинаковый план, это отражено same_as_baseline, а не выдано за улучшение. Бюджет задаётся comparison_budget_seconds, допустимая уступка площади — area_concession_mm2.

## Проверяемое предложение модели

`POST /assistant/intent-proposals`: dataset/customer/operator/request_text; requested_goal/compare_variants optional, allow_ai=false по умолчанию. Тот же локальный разбор сохраняет строки и missing facts. При явно разрешённом AI используется существующий ResilientClient с единственным ToolSpec submit_intent_plan. Модель может предложить только enum goal, compare flag, текущие line_refs/missing_line_ids и строго разрешённый порядок шагов. Любые SQL/URL/дополнительные поля, чужие ссылки, иной DAG или противоречие явному выбору отвергаются; сохраняется fallback с причиной и реальными attempts. Модель не задаёт цены, размеры или количество и ничего не применяет.

Результат — immutable proposal с origin=model/deterministic/fallback, model_call_count, provider/model_id, prompt_version и input_hash. Создание плана с proposal_ref проверяет исходных customer/operator/request/KB и соответствие выбранной цели/вариантов. Настоящее подтверждённое предложение модели даёт plan origin=model_assisted_typed_plan; proposal_model_call_count отдельно отражает уже выполненные вызовы, execution model_call_count остаётся0 (не считать их второй раз). Неизвестные параметры уточняются теми же формами и версиями.

`docs/ai/evidence/next-stage/real-intent-proposal.json` — реальный HTTP/SQLite и BasisWeb gpt-6.1-terra:1 model call,553 input/64 output tokens, валидный typed draft→канонический план,0 резервов. Это доказательство подключения, не независимый экзамен качества и не «чистый ответ LLM»: модель предложила структуру, код проверил факты/граф и будет выполнять команды.

## Проверки и границы

`tests/intelligence/test_intent_plans_runtime.py`: настоящие HTTP/import/C2/C3/SQLite; цены формы и плана, уточнение одной позиции, unknown total, absence of unconfirmed reserve, repeated draft without duplicate quotes, joint job→reserve, durable reload, foreign owner, missing human confirmation, unknown command и отменённая quote revision.

Полный intelligence suite этого checkpoint прошёл. Browser/EXE, независимые скрытые workflow и варианты D1 принимаются интегратором отдельно. Реальные человеческие измерения не подменяются тестовым временем.
