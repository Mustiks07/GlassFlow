# Детерминированное предусловие running-cancel

Linux CI выявил ещё одну неатомарную границу старого теста: GET успевал увидеть running+valid, но настоящий worker мог естественно завершиться до POST cancel. Completed в этом случае не является потерей checkpoint, однако **разрешать completed как PASS проверки running cancellation нельзя**.

Статически подготовлен test-only top-level spawn wrapper `controlled_running_scenario_worker`. Он вызывает настоящий `solve_scenarios` с делегирующим context. Первый настоящий incumbent направляется в **настоящий ProcessContext.incumbent**, то есть проходит исходный independent validator, process pipe, coordinator persistence hook и SQLite. После отправки callback ограниченно ждёт действительный `ProcessContext.cancelled()` и поднимает штатный Cancelled. План/pipe/БД не подменяются.

`dataclasses.replace` меняет только function конкретного handler в тестовом Services; validate, persist_incumbents, limits и hooks сохраняются. Wrapper top-level и пригоден для spawn; вложенный delegating context создаётся уже внутри worker и не сериализуется. Ожидание после публикации ограничено 12 секундами; отсутствие отмены завершает тест ошибкой, а не успехом. Новый gate не добавляется в production.

Тест продолжает требовать:

1. Реальный running job и полный независимо проверенный incumbent.
2. Ответ REST cancel с `state=running` и `cancel_requested=true`.
3. Terminal **cancelled**, без допуска completed.
4. Равенство полного checkpoint атомарному ответу cancel и после reopen.
5. Открываемость и полное равенство каждого наблюдённого sealed scenario.

Это controlled interleaving для проверки инварианта отмены, не производительный/латентностный benchmark и не моделирование естественной длительности solver. Он убирает внешнее предположение «worker обязательно ещё работает к моменту cancel», сохраняя настоящие предметные данные/валидацию/транспорт/хранение. Предыдущие исторические FAIL и native results не переписываются.

**Статус: код подготовлен, запуск намеренно not_run до RESUME.** Во время final600 quiet window проверяющий не запускает tests/solver/native/browser/render/build. После RESUME требуется targeted pytest и Ruff на финальном source, затем Linux CI; статический разбор не объявляется PASS нового теста.

После RESUME: final source92 принят в независимый worktree (merge7011b305; продуктовый source92 не редактировался). Focused pytest `-k running_cancel` **PASS** через настоящий spawn worker, Ruff для всего `tests/next_acceptance` **PASS**. XML `gated-cancel-final-source92.xml`. Completed не допущен; REST cancel зафиксирован в running, terminal cancelled, checkpoint и domain resources пережили reopen. Это local Windows focused acceptance controlled interleaving; Linux CI ещё отдельный обязательный check. Исторический not_run выше фиксирует соблюдение quiet window, а не текущее состояние теста.
