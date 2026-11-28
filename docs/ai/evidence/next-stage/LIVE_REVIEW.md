# Ограниченный live-прогон: провайдер доступен, качество НЕ принято

28 ноября 2026. Runtime этого C3 checkpoint, prompt assistant-v8-exact-signed-spans-2026-11-28. Критические E026/E027/E028/E031/E038/E053/E054/E065/E069/E072/E079/E080 — известная регрессия, один повтор; это не новый слепой экзамен.

## Доступность и бюджет

Официальная group-страница, переданная пользователем, через свой JS/API подтвердила HTTPS chat/completions endpoint и каталог моделей. Credential использовался только в RAM; ключи/содержимое аккаунта в evidence не сохранены. Bounded preflight: gpt-6-luna 2406ms и gpt-6.1-terra 2656ms, по одному настоящему вызову, точный returned model. Paid mode выключен, включён только явно разрешённый included quota.

Для качества выбран gpt-6-luna: максимум400000 quota tokens, retries0, request timeout10с/turn deadline30с, max_tool_iterations5. После завершения фоновых provider requests нет. Весь critical run:41 model calls,0 provider errors;70097 input/2096 output/204 thought tokens. Это небольшой ограниченный расход, не половина предоставленной квоты.

## Строгий результат

- 12/12 задач получили отображаемый результат;11/12 автоматически соответствовали ожиданию.
- 5 ответов llm_tools,7 fallback,0 deterministic/cache.
- 11 попыток учитываются как online:5 model final +6 rejected model answers. Успешны4/11 =36,36%; acceptance FAIL при пороге95%.
- 6 ответов модели отвергнуты действующей защитой;0 неподтверждённых утверждений показано пользователю. Локальный безопасный fallback не повышает online accuracy.

Числа берутся из `luna-critical/live_basisweb_gpt-6-luna.json` и инкрементального `.jsonl`. Состояние провайдера в этом прогоне улучшилось относительно прошлых503/timeout; это не гарантия постоянной доступности.

## Разбор конкретных исходов

| Случаи | Причина | Действие |
|---|---|---|
| E026/E031/E053/E069/E080 | claim:unbound_commercial: модель перефразирует/дописывает коммерческое утверждение вне точной domain reference | Защиту C3-F5 не ослаблять. Сохранять fallback; дальнейший кандидат — более строгий выбор claim_refs с доменным renderer, затем новый честный прогон |
| E038 | verifier_rejected при пустом перечне numeric claims; согласование статуса/неизвестной цены | Не считать model success. Отдельно проверить соответствие needs_manager/clarification доменным unknown-фактам |
| E028 | iteration_cap | Ограничение сохранило локальный ответ. Не увеличивать бесконтрольно calls; проверить минимальную последовательность catalog→quote→submit |
| E054 | Единственный показанный auto FAIL: «Модели AB1012 нет в каталоге» вместо literal expected «AB1012 в каталоге нет» | Вручную смысл совпадает, цены не выдуманы. Исходное ожидание/балл не изменены и FAIL не пересчитан в PASS |

Другие четыре успешных online случая не доказывают≥95% на полном наборе. Раскрытые локальные149/149 и независимые deterministic30/30+QA8/8 — другие виды проверки. Гибридный режим сохраняется, live AI не принят; critical×3 и новый независимый live экзамен остаются not_run.

## Сопоставимое сравнение v9 после конкретных изменений

Source4a35bc0. Обе модели получили те же12 critical и одинаковые700 output/6 iterations/15с request/40с turn, retries0/cacheoff. Прогон остановлен breaker без ожидания минуты и бесконечных повторов: LUNA2/12,Terra7/12; остальные10 и5 not_run. LUNA6 calls/1timeout,0 из1 online;Terra16 calls/1timeout,1 из6 online. Оба FAIL, ранняя остановка не позволяет объявлять сравнительного победителя. Квотный дебет24277+86685=110962, отдельное evidence wave2-budget.json. С учётом настоящего model proposal2619 —113581, меньше дополнительного предела1млн.

Terra обнаружила предметный пробел: безопасный текст с повторным запросом уже известных размеров мог считаться model final без calculate_quote и полного итога. Поэтому v10 передаёт модели текущий подтверждённый доменный контекст, требует canonical quote для полноценной заявки и даёт ограниченный обратный сигнал внутри прежнего бюджета итераций. Финальный domain gate также блокирует незавершённую задачу. Неизвестные параметры по-прежнему уточняются; F5 и frozen evaluator не ослаблены. Два scripted regression и два прежних input-binding regression PASS. Они не live-измерение.

Путь model tools содержит доменный расчёт/renderer подписанных reference: это модельно управляемый гибридный ответ, не чистый непроверенный текст LLM. В итоговых сравнительных evidence это указано отдельно; fallback не повышает online accuracy.

## Итоговый v10 на фиксированном runtime

Runtime commit3f44de72dc3898628196d749cafb40eddaebc53c. Ни verifier, ни frozen ожидания не менялись. Обе модели получили все12 известных critical, по одному повтору, одинаковые700 output/6 iterations/15с request/40с turn, retries0/cacheoff.

| Модель | Строгий online результат | Пути | Реальные calls / ошибки | Квотный дебет |
|---|---|---|---|---|
| gpt-6-luna |9/12=75%, FAIL |10llm_tools,2fallback,0cache |28/0 |40459 |
| gpt-6.1-terra |11/12=91,67%, FAIL |12llm_tools,0fallback/cache |28/0 |83375 |

В обоих прогонах0 неподтверждённых утверждений показано клиенту. Все четыре вычислительных E026/E027/E028/E031 теперь завершены настоящим model tool path с правильными суммами. LUNA передаёт E038/E053 локальному fallback; Terra их завершает через модельные tools.

E054 у v10 остаётся предметно неполным: LUNA говорит, что цена не указана, Terra — что цену не удалось найти, но не сообщает явно, что сам AB1012 отсутствует в каталоге. Это нельзя автоматически считать только перестановкой слов из v8 или вручную повысить до12/12. Результат frozen evaluator сохранён. Следующий кандидат — общий typed absent-catalog fact/reference для неизвестных артикулов, без хардкода конкретного теста, с независимой новой проверкой.

451 intelligence PASS/3 прежних SKIP на этом коде за207,65с; это offline/HTTP/provider doubles, а не live приёмка. Внутренний≥95% ещё не достигнут/не подтверждён новым независимым экзаменом. Критические×3 и широкий независимый live остаются not_run. Гибридный безопасный режим сохраняется, модель не включается автоматически.

Вся дополнительная wave2-квота: зарегистрированные comparison counters234796 плюс консервативная верхняя граница model proposal2619 (553input/64output по Terra без скидки cache), **не более237415**, ниже разрешённого1млн. Детали в wave2-final-budget.json. Ключ не сохранён, paid mode выключен, все provider requests завершены; новых повторов после этого checkpoint не запускалось.

## Следующая разрешённая wave3: scoped identity, v11

После фиксации v10 root отдельно поручил закрыть typed absent-catalog неполноту. Runtime6d373e41401fd680a24a14ea3c232e788ae656b3, prompt assistant-v11-scoped-catalog-identity-2026-11-28. Generic lookup доказывает только текущее состояние KB, различает priced/price_unknown/absent/unresolved/conflict. Никакой конкретный отсутствующий код или текст frozen ожидания не зашит в runtime. F5 verifier и evaluator не менялись.

Первый реальный HTTP-in-process/import/SQLite/provider probe: status всех новых ZX9472/QL2067 и существующего отсутствующего артикула корректен, AB1001=present_price_unknown, fuzzy=unresolved. Но первый provider call timeout12с; breaker не повторял его, остальные ответы получены fallback с0calls. Это BLOCKED для model quality, а не успешный live тест; domain API и ответы при этом полны. Консервативный reservation debit52590 сохранён.

После истечения cooldown отдельно выполнена известная12-case regression Terra.28 calls,0 provider errors;11llm_tools/1fallback/0cache, строгий11/12=91,67% → **FAIL** при≥95%. Исторический E054 теперь действительно завершён моделью через проверенный absent reference. Единственный отвергнутый E038: model paraphrase commercial assertion, claim:unbound_commercial; безопасный полный fallback показан клиенту. Это ограничение осталось, критерии не ослаблены. Модельная нестабильность/различие одиночных повторов не позволяет объявлять95% по прошлому прогону.

Два новых кода дополнительно проверены после восстановления провайдера: ZX9472/QL2067 —2+1 реальных model calls,0 ошибок, оба llm_tools с полным scoped absence и актуальным evidence. Это подготовленный connection/regression probe, не новый слепой экзамен. Текст выбирается моделью через типизированные domain references, а проверяется/раскрывается кодом; он не называется чистым непроверенным LLM текстом.

Полный intelligence suite на6d373e4:463PASS/3прежнихSKIP за209,45с. Общий дополнительный quota debit upper bound **429905≤1000000**, paid false. Все provider requests закончены. Итоговые source/counters — v11-budget.json, ответы — v11-gpt-6.1-terra/, probes — v11-identity-real-probe.json и v11-new-code-model-proof.json. Широкая независимая live приёмка и critical×3 остаются not_run; гибридный рабочий режим сохраняется.
