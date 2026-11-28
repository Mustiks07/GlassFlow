# C2 — следующий этап GlassFlow

28 ноября 2026. Ветка `codex/next-cutting`, worktree `C:/Users/User/Documents/ChatGPT/GlassFlow-next-cutting`, база `ef2c24a` (сохранённый план поверх main `e2694e9`). Изменения принадлежат C2; интеграция/main/сборка — Pro.

## F0: выполнено в модуле, ожидает независимой интеграционной приёмки

Настоящий HTTP TestClient + временная SQLite на исходном ef2c24a повторил сохранённый probe: родитель 600×400 (240 000 мм²), ответы 200/200, четыре доступных ребёнка 960 000 мм². После исправления тот же probe: 422/422, ноль новых детей. Сырые scratch-результаты `.qa/differentiation_child_balance_result.json` в данном worktree; старое свидетельство в основном checkout не изменено.

Исправлено:

- один физический набор выходов на consumed parent; CAS повышает версию родителя; новые ID/ключ/ссылка исполнения не обходят запрет повторной выдачи;
- проверяются суммарная площадь, обе стороны, bounds и непересечение детей/изготовленных деталей;
- available требует координаты, оператора и реальное canonical `cut_execution`, подтверждённое immutable U06 `MaterialUseRow`; actual plan повторно проходит независимый геометрический validator;
- planned layout сам по себе не становится evidence; неизвестные geometry/execution остаются withdrawn draft;
- существующие непроверенные дети также исключаются из availability snapshot и DTO; обычные restore/consume не обходят проверку; исторические записи/резервы/факт расхода не удаляются;
- проверка существующего полного draft набора через `/children/verify` меняет его статус, не создаёт новые физические куски;
- audit хранит manufactured/children/parent/unclassified remainder. Последнее не объявлено измеренным отходом или пропилом. Официальный зазор 3 мм не считается реальным kerf;
- одна родительская транзакция охватывает CAS, children, audit и idempotency; ошибка второй вставки откатывает первую и CAS.

Новые additive поля: `ChildRemnant.x_mm/y_mm`; `ChildRemnantsRequest.execution_ref/execution_version/operator/note`. `POST /remnants/{id}/children` принимает Idempotency-Key. `POST /remnants/{id}/children/verify` проверяет все существующие withdrawn children с прежними ID/размерами. `GET /cutting/material-balance-audit?dataset_id=...` — read-only отчёт по старым деревьям, превышению площади, непроверенным детям и историческим reserved/consumed; доступность непроверенных available уже карантинируется доменным read model. Новая таблица/миграция не требуются: output-set живёт в canonical cutting audit.

Проверки с PYTHONPATH данного backend и существующим окружением Python 3.12:

```
python -m pytest tests/cutting/test_physical_outputs.py tests/cutting/test_inventory_api.py -x
22 passed, 1 dependency deprecation warning, 20.34s
python -m ruff check backend/glassflow/modules/cutting backend/glassflow/contracts/cutting.py tests/cutting/test_physical_outputs.py
All checks passed
git diff --check
PASS
```

Новые 10 случаев включают overflow, неправильную сторону/bounds, overlap, карантин, семантический повтор/new IDs/new key, restart, два параллельных запроса, rollback частичной записи, старый child и два настоящих full-stack HTTP маршрута с импортированной KB → quote/order/reserve/handover → execution/U06 → children (с draft-first verify и напрямую). Это синтетические новые размеры и реальная композиция сервисов, не официальная закрытая или человеческая приёмка.

Ограничения F0 checkpoint: UI, общие схемы, EXE и независимый reviewer ещё не проверены здесь; Pro регенерирует объединённые контракты. Фактические выходы пока регистрируются после завершённого U06 отдельной безопасной командой; D3 должен включить выходы в момент U06 confirm атомарно и дать проверяемую производственную программу. Непроверенная старая физическая история не «исправляется» удалением SQL.

## Следующее

Независимое ревью Pro добавило две F0-регрессии: рекурсивная проверка всей цепочки предков (локальная геометрия внука не «отмывает» непроверенного consumed родителя) и фильтрация/pagination по effective availability. Исправлены; `test_physical_outputs.py`: 11 PASS,7.65с; Ruff PASS. Доказательство actual execution также проверяет происхождение родителя до replay.

1. Передать F0 SHA Pro и независимому проверяющему.
2. D1: общие версионные snapshots и полные альтернативы с scope objective/lexicographic stage; endpoint/DTO согласовать Pro/C1/C3 до реализации.
3. D3: independent cut program replay + execution outputs в U06; частичное исполнение не должно ослабить final receipt.
4. D5: certificates для произвольного snapshot, scoped bounds и независимая проверка; поиск/benchmarks только в согласованном бюджете, без выдуманного optimal или обязательных 65%.
