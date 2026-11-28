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

Текущий planner — `deterministic_typed_plan`, model_call_count=0. Это рабочий локальный путь и форма той же задачи, не live-ответ модели. Существующие model-first/hybrid измеряются отдельно. Множественные D1 альтернативы подключаются к canonical scenario API отдельным checkpoint после его готовности; один joint selection не называется двумя вариантами.

## Проверки и границы

`tests/intelligence/test_intent_plans_runtime.py`: настоящие HTTP/import/C2/C3/SQLite; цены формы и плана, уточнение одной позиции, unknown total, absence of unconfirmed reserve, repeated draft without duplicate quotes, joint job→reserve, durable reload, foreign owner, missing human confirmation, unknown command и отменённая quote revision.

Полный intelligence suite этого checkpoint прошёл. Browser/EXE, независимые скрытые workflow и варианты D1 принимаются интегратором отдельно. Реальные человеческие измерения не подменяются тестовым временем.
