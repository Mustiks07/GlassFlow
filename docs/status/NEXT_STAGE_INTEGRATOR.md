# GlassFlow — выполнение следующего этапа

28 ноября 2026, Asia/Qyzylorda. Команда Vtiposhniki. Статус: **в работе**, новый релиз не объявлен принятым.

## База и распределение

- Пользователь явно поручил выполнять сводное задание после подготовки плана, с субагентами.
- Fetch выполнен; origin/main = e2694e9cbbcb20dcc7b4279f46c6cd7ba1e8caca.
- База плана ef2c24a001d5af1ae022ab32002e0e427b5a93e7 включает текущий main и единый план.
- Worktree: C:/Users/User/Documents/ChatGPT/GlassFlow-next-stage-integration, codex/next-stage-integration.
- Фактические опубликованные HEAD: Pro 9f5b9dd92c01c016a9ac44cdf457bbcf277b7114; C2 589747291ce6d4f0db0c55f2088b8341d4121534; C3 27f9f8bd88ace9c335706bebc8cd7f184ce20ccd; C1 877c122bd8249f6996cd85f01b8c1034a622fb7c. Единственный новый C3 commit относительно main — отчёт неуспешного live-прогона, его результат не PASS.
- C2: отдельная codex/next-cutting — F0, затем D1/D3/D5.
- Независимый проверяющий: codex/next-independent — замороженный экзамен и runtime-проверки без app-правок.
- C1: codex/next-ui — публичный buyer evidence, интерфейс существующего дизайна, новые формы/материалы.
- Pro: экономика без фиктивных измерений, recovery/NEW и общая интеграция.

## Первые факты

- `uv sync --locked --all-groups`: PASS, новая локальная .venv из lock-файла.
- Независимый экзамен заморожен до runtime, manifest SHA256 569532bc3a556af6b8ef12401e6b40b9f80c475c4003af0024c4268fb6fbabae. Первый HTTP/SQLite baseline: 30/30 assistant deterministic, 0 model calls; 8/8 QA. Это не browser/live/human приёмка; после раскрытия набор становится регрессией. 10 будущих workflow/proof протоколов пока not_run.
- F0 повторно воспроизведён C2 через настоящий HTTP TestClient/SQLite: два 200, четыре доступных ребёнка 960000 мм² из родителя 240000 мм². Независимый агент подтвердил переполнение и доступность при неизвестной геометрии. Исправление ещё не принято интегратором.
- Пользователь назвал Илияса и Мырзабека для запуска на других ноутбуках и настоящих пар трудозамеров. Протокол/проведение/результаты пока not_run; автоматическое время за человеческие замеры не выдаётся.

## Экономическая проекция — локальный checkpoint

Добавлен отдельный immutable сценарий `/economics/projections`, использующий настоящие сопоставимые источники C2. Он не создаёт синтетические LaborStudy и не ослабляет десять пар measured wizard. Отсутствующее допущение времени даёт `labor_capacity_value_tg=null/not_included`, не доказанный нулевой эффект. Явное отрицательное время допустимо; проверяются отрицательный итог/окупаемость и sensitivity. Основная арифметика переиспользуется с measured economics. Новый PDF отдельно помечен сценарием с допущениями; существующие пользовательские файлы не заменяются.

Проверка `uv run pytest tests/platform/test_economic_projections.py tests/platform/test_economics.py tests/platform/test_audit_wizard.py -q`: 5 PASS (HTTP/import/C2/SQLite/PDF и прежние guards). Визуальная приёмка PDF и настоящий browser пока not_run. Общие схемы будут перегенерированы из объединённого Python DTO.

## Следующий шаг

Принять первый F0 commit с независимыми регрессиями; подключить новую проекцию к настоящему UI; реализовать recovery/NEW поверх canonical services. Все A–G/D1–D6 остаются по единому плану, частично выполненный checkpoint не означает завершения этапа.

## F0 / независимая повторная проверка

Интегрированы b3381ac, cbee832, переносимый тест889c695, recovery holds dac01e0 и новые tokens d0b0931. Исправлены баланс/геометрия/один output-set, неизвестные дети остаются withheld; проверяется вся цепочка предков, legacy availability quarantine сохраняет raw историю. Root нашёл при ревью обход через старого непроверенного предка и непереносимый test import; оба исправлены агентом, тесты не отключались.

На runtime defd980 повторён `uv run python tests/next_acceptance/run_frozen_http.py --output docs/release/next-stage/independent/after-f0-http.json`: assistant30/30 deterministic0model, QA8/8, F0 physical2/2 PASS. Это раскрытая HTTP-регрессия, не новый blind/live/EXE экзамен. Десять скрытых workflow-протоколов и product small-oracle до проверки остаются not_run; runner дополнен явным счётчиком withheld, чтобы открытый срез не скрывал этот остаток.

## D2 — события изменений и защита обязательств

Добавлены `/recovery/events` и `/{id}/resolve-hold`: подтверждённый замер/дефект/недоступность либо пересмотр зависимостей после внешнего изменения. Используются canonical C2 mutations, orders/baskets recheck и локальные reminders. Записаны before/after inventory tokens, KB version, прежние/новые версии/состояния зависимостей и неизменяемые обязательства.

Недоступность/дефект зарезервированного куска не снимает резерв: активный hold блокирует новый подбор, резерв, восстановление и U06 расход. Владелец явно освобождает допустимый резерв, затем оператор применяет наблюдённое изменение. Переданное/завершённое не переписывается, остаётся needs_human. Подтверждённые оператором интервалы сохраняются; их impact не объявляется найденным robust-планом. Подключение полного solve/confirm идёт после C2 D1 helpers.

`uv run pytest tests/platform/test_recovery_events.py -q`: 3 PASS, настоящий import/KB/order/reservation/HTTP/SQLite, measurement→stale, unaffected draft, hold→no consume/no silent release, immutable handed-over, explicit owner release→defect. Ruff/diffcheck PASS. Новые browser/full-repair сценарии ещё not_run.

## D6 — подтверждённые форматы и поступление

Добавлены `/procurement/catalog` (версионированные форматы с отдельным основанием цены листа), `/procurement/plans` (потребность NEW из реального плана C2, общие MaxRects/independent geometry validation) и `/procurement/plans/{id}/receive`. План — эвристическое предложение, не минимум листов и не заказ поставщику. Готовое закалённое допускается только по явной записи каталога с точными размерами, без раскроя. Отсутствующие форматы/цены дают needs_data/null; площадь оставшегося материала не объявляется доступным ребёнком или измеренным отходом.

Раскладка считается без пишущей транзакции; перед сохранением повторно проверяются склад и версия каталога. Подтверждённое оператором поступление создаёт working/original=false материал и receipt в одной транзакции. Один документ/физический лист нельзя принять дважды даже с новыми HTTP ключами; исходное конкурсное покрытие не меняется.

`uv run pytest tests/platform/test_procurement.py -q`: 2 PASS, реальные import/C2/SQLite/HTTP, неизвестные факты, версия каталога, цена с собственным основанием, одновременный приём одной поставки, повтор с новым receipt_ref, устаревший склад. Test catalogue/receipt — явно синтетические регрессии, не доказательство настоящей закупки. Ruff PASS. UI/реальный каталог KSM/полная внешняя приёмка пока not_run.

Независимое замечание C1 принято: получение листа не доказывает отсутствие дефектов. Receipt теперь обязательно содержит отдельный осмотр каждого sheet_id (материал, фактические размеры, defect) и human_confirmed_inspection. Нет неявного defect=false. Размеры/дефект сохраняются фактически; отличие от предложения требует нового раскроя и явно отражается предупреждением. Повторная объединённая проверка procurement/recovery/F0:16 PASS; это регрессия API/SQLite, не настоящая поставка.
