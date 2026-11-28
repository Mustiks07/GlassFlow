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

## D5: независимый сертификат произвольного снимка

Добавлен `proofs.py`: полный набор eligible part×remnant assignment columns; part≤1, expanded-area для обычного стекла, tempered-piece≤1 и независимо проверяемые pair-incompatibility cliques. Ограниченная LP предлагает dual, округление вверх и точное исправление дефицита дают рациональный сертификат; verifier не вызывает solver и проверяет полноту колонок, допустимость каждого неравенства, неотрицательный dual, покрытие objective и точный итог. Привязка к canonical input hash, правилам, maximize covered-part-area и первому лексикографическому этапу. Это глобальная верхняя граница релаксации, не найденный план и не оптимальность по другим целям. Температурный допуск ±2 не подменяется площадью листа.

`GET /plans/{id}/quality-certificate` возвращает certificate/report для актуального captured snapshot и independently feasible incumbent либо без incumbent evidence. `POST /cutting/certificates/verify` проверяет скачанный сертификат против текущих входов/правил. Работа LP выполняется после закрытия read scope, без write transaction. Новых таблиц нет.

Семь D5 проверок: tiny exhaustive integer-grid oracle, три семейства новых размеров; tempered tolerance; полнота колонок, подмена dual/итога/правил/версии; zero-eligible без ложного optimal; настоящий HTTP download/verify/tamper. Пройдено `python -m pytest tests/cutting/test_quality_certificates.py -x`. Применён Ruff import fix. Общая интеграционная приёмка и сравнительный поиск ещё не выполнены; historical62,511% автоматически не переносится.

## D1: полные версионные сценарии

`scenarios.py` содержит prepare_scenario_job/solve_scenarios/validate_scenarios/store_scenarios/get_scenario/confirm_scenario. Общий DecisionSnapshot фиксирует geometry/rules/source hashes, inventory+reservation versions и commitments hash. Поддерживаются dataset portfolio (`base_plan_id`) и canonical multi-line basket (`selection_ref`). Стратегии max_area, whole_orders с явной уступкой площади, min_changes, free_original, preserve_known_orders; одинаковый результат явно same_as_baseline, отсутствие результата not_found без заявления невозможности. Whole-order поиск использует существующий pattern pool/MILP secondary-floor, не второй solver. Метрики каждого полного плана пересчитываются на одном общем снимке; кандидат/дельта/сертификат перепроверяются coordinator.

Профиль operator_interval_lower использует low размеры только в worker snapshot, без изменения настоящего склада; nominal сверяется с текущим, low≤nominal≤high, оператор обязателен. Для robust кандидата отдельно валидируется high endpoint, что существенно для закалённого стекла с ±2. Никаких вероятностей дефекта из интервала.

API: POST `/cutting/scenarios/solve` → durable cutting.scenarios job; GET `/cutting/scenarios/{id}`; POST `/{id}/confirm`. Выбор global portfolio использует canonical store_solver_plan/commit с expected versions и owner guard; выбор basket создаёт новый canonical cut_selection и возвращает selected_selection_ref/version для обычных bind/confirm/reserve. Сам выбор basket не резервирует материал. Изменение склада/KB/обязательств делает сценарий stale; попытка снять действующий hard lock через новый request запрещена.

Root registration needed: Handler(solve_scenarios,validate=validate_scenarios) и store_scenarios result hook в production composition. Новая таблица не нужна, DecisionScenario хранится в существующем ObjectRow. OpenAPI/UI/EXE интегрирует Pro/C1.

`pytest tests/cutting/test_decision_scenarios.py -x`:5 PASS20.98с, включая настоящие durable spawned workers/SQLite/HTTP для новых ID/размеров, preview без резервов→confirm/replay→один reserve, stale, full free-piece alternative, robust не изменяет actual stock, а также импорт KB→две строки/три детали→совместный basket selection→два полных сценария→новый canonical selection→обычный reserve. Все synthetic данные явно тестовые; это не закрытая конкурсная приёмка.

Независимое ревью Pro добавило две F0-регрессии: рекурсивная проверка всей цепочки предков (локальная геометрия внука не «отмывает» непроверенного consumed родителя) и фильтрация/pagination по effective availability. Исправлены; `test_physical_outputs.py`: 11 PASS,7.65с; Ruff PASS. Доказательство actual execution также проверяет происхождение родителя до replay.

## D3: программа, физические выходы и частичное исполнение

Добавлены production.py/execution_production.py. Производственный профиль вводится оператором: guillotine_rectangular, equipment_ref, kerf_mm, confirmed_by, note. Он отделён от правил официального валидатора; зазор3мм не считается kerf. Pure builder предлагает дерево резов, независимый replay восстанавливает все реальные прямоугольники, не допускает повторного использования узлов/ID, сверяет каждую деталь и точный физический баланс. Для закалённого — целый кусок без резов, физическая площадь родителя отдельно от номинального допуска ±2. Если исходная геометрия не имеет найденной программы для профиля, возвращается not_certified; отдельно ищется проверяемая guillotine-перестройка без молчаливой замены факта, с дельтами и отдельным подтверждением оператора.

API и DTO типизированы:

- POST `/cutting/cut-program` → ProductionProgramEvidence, `/verify` → ProductionReplayEvidence;
- POST `/cutting/executions/{ref}/production` → ProductionAttachmentEvidence. Существующий cut_execution неизменяем в SQLite: создаётся НОВЫЙ immutable execution_ref/version1 с source_execution_ref и подтверждёнными программами/выходами. Старый artifact побайтно не переписывается; U06 использует возвращённый ref;
- POST `/{ref}/progress` → ExecutionProgress: монотонный операторский счёт завершённых операций, append audit, optimistic version и idempotency; не датчик;
- GET `/{ref}/production` → история; GET `/cutting/executions?dataset_id=...&subject_type=...&subject_id=...` и GET `/{ref}` → typed list/detail для обнаружения частичного исполнения после reload без ручного ввода ID.

При partial progress обычный release/consume/re-measure не отменяет состоявшийся рез. Новое исполнение B/новые ID на тот же физический scope не обходят блокировку, даже без production attachment и после рестарта. Лишь завершение того же canonical исполнения позволяет U06 final. Складские версии и snapshots учитывают progress/holds.

U06 confirm теперь атомарно выполняет consume, регистрирует проверенные children/zero-reusable-output balance, пишет audit и возвращает receipt для общего immutable ledger. Ошибка caller после реальных children откатывает stock, parent CAS, outputs и ledger целиком. Детали + дети + явно modelled kerf + unclassified scrap = родитель; scrap не выдаётся за измеренный отход. Программы/выходы включены в validation_ref. Дети остаются non-original и не увеличивают официальную конкурсную площадь/карточки.

F0 дополнительные исправления: AuditEvent.details расширен до JsonValue, чтобы GET cutting/events после nested balance не возвращал500. Безопасный legacy raw-available/effective-quarantine набор может пройти verify с прежними ID/геометрией, только без reservation/hold/descendants; невалидные старые деревья остаются заблокированы. Это проверено настоящим HTTP, не вечная заглушка карантина.

Проверки: единый targeted прогон F0/D1/D3/D5/holds/inventory/read snapshots — **51 PASS66.82с** (checkpoint перед добавлением list/detail); после list/detail новый runtime partial-restart тест сам обнаруживает execution через GET list, затем GET detail, восстанавливает программу, завершает прогресс и подтверждает расход. Два полных реальных HTTP маршрута прошли **2 PASS10.26с**; program/replay+runtime до list —8 PASS9.37с; F0 legacy/history —12 PASS15.27с. Ruff PASS. Все данные обозначены synthetic, реальные сервисы/SQLite/импортированная KB без fake domain adapters. Fault injection отмечен отдельно. UI/EXE, человеческая физическая работа и независимое ревью этого SHA — ещё не выполнены здесь.

## Следующий точный шаг

Дополнительный runtime checkpoint после независимого ревью: **12 PASS40.52с** (`test_decision_scenarios.py` + `test_execution_production.py`). Активный KB head/version, mapping versions и AI settings version входят в DecisionSnapshot; реальный HTTP rollback к уже сохранённой KB без новых SourceRow делает сценарий stale. Доменный commit общего плана отдельно блокирует освобождение частично порезанного куска, как и оба прямых release endpoint. Новый typed readonly POST `/plans/{id}/cut-program` и `/verify` связывает существующий dataset portfolio/solution.csv с D3 без изменения U06 subject/ledger; производственный профиль обязателен, физическое исполнение=false.

D1 worker теперь публикует independently validated полный scenario bundle как job incumbent уже с первого допустимого базового плана и после каждого варианта. Cancel сохраняет complete baseline и явно незавершённые alternatives, с тем же input/snapshot/certificate; corrupt metrics checkpoint отвергается. Полный runtime-прогон уже использует настоящий Coordinator/ProcessContext для этих checkpoint, отдельная детерминированная cancel-проверка не выдаётся за внешнюю приёмку.

1. Передать D3 SHA Pro/C1 для UI и независимой проверки; регенерация схем — из объединённых DTO.
2. Независимо проверить объединённый D1 checkpoint/recovery и D3 UI после рестарта.
3. D: исследовать адресную гипотезу reduced-cost upper-bound prioritisation точного pricing; это не прежний N11 scarcity LNS. Зафиксировать протокол и дождаться согласованного окна без параллельных тяжёлых тестов. Никаких заявлений выигрыша до одинаковых бюджетов/повторов/изменённых входов.
4. Общие acceptance/EXE/поставка — у интегратора; математика не заменяет найденный план, внешний оператор и физические измерения не заменяются тестами.

## D / H1 — подготовлено, измеренное сравнение НЕ ЗАПУЩЕНО

`docs/experiments/next_cutting/loss_analysis.py` заново независимо проверил исторический настоящий CSV `ab5b44a`:59,1766821%,111174700мм². Новый generic rational certificate для точных исходников даёт верхнюю границу62,9277817%; это слабее специализированной исторической62,511…%, не найденный результат. Полные hashes/по-материальные NEW/eligibility/conflict choices и exact certificate сохранены в loss-analysis*.json. Наибольший relaxation potential:clear-6≈2,426м²,clear-4≈2,321м²,mirror-4≈1,314м². У tempered bound gap0, хотя есть individually eligible NEW: это показывает ограничение конкуренции за целые куски, не обещает прироста.

H1 — новая исследовательская гипотеза: fractional-capacity reduced-cost priority точного pricing вместо случайных6остатков. Не повтор N11 scarcity LNS. Source/protocol и9inputs frozen до trials; baseline и candidate с одинаковыми observer counters,20с/1CPU/1GiB,seeds11/29/53,open+2новыхfamilies. Promotion gates зафиксированы; unexercised stage не даёт attribution. Драйвер сохраняет каждый trial, selected placements/hashes, все ошибки и late returns. Production не импортирует этот эксперимент и остаётся baseline. Тяжёлый benchmark ожидает отдельного согласованного quiet compute окна после независимой приёмки D1/D3 и окончания параллельных работ. Слот передаётся проверяющему; выполнение общего задания продолжается интегратором.

## Независимая вторая волна: исправления выполняются

После merge root e296d53 и независимых591fcfc воспроизводимые дефекты приняты, H1 не запускается. Первый фикс: каждый значимый D1 checkpoint получает отдельный sealed scenario_id; семантический dedupe сохраняет точный результат, tie-only публикации throttled, финальный checkpoint/result совпадают. `store_scenarios` idempotent по sealed_result_sha256 и не перезаписывает уже выбранный ObjectRow/version. Сначала публикуется complete max_area baseline, остальные незавершённые варианты явно not_found. Модульная проверка cancellation + настоящая запись/GET checkpoint + повтор hook после человеческого выбора:1 PASS1.39с. Полный durable running-cancel/restart требует root Handler.persist_incumbents для cutting.scenarios и nested hook; этот интеграционный критерий пока не объявлен PASS.

После merge shared U06 5acd557: C2 assessment сравнивает обе стороны каждой фактической детали с pinned OrderFacts.requested_dimensions или immutable cut_selection (ротация разрешена); premium/template берутся из точной принятой ревизии QuoteRequest, не latest quote послеhandover. Вычисляются requested_geometry_difference_part_ids и unused_remnant_ids по actual placements + наблюдённым физическим резам. Подтверждённый root-координатором untouched return атомарно release unused, consume used, постверсии покрывают весь scope; receipt state consumed_with_returns и точные released_unused IDs. Возвращённый кусок не создаёт child; такой production набор отвергается до резов. Terminal bundle history сохраняет первоначальные post versions и не перечитывает будущие резервы другого менеджера. ExecutionCreate idempotency использует inherited idempotency_payload для старых request hashes.

Независимые красные U06-regressions + root equal-area test + прежние D3 runtime:5 PASS19.39с. Дополнительные actual HTTP: ревизия latest quote послеhandover не подменяет accepted shape; допустимая ротация не требует ложной причины; полный explicit return + actual child + второй менеджер на возвращённый кусок + semantic replay:3 PASS8.83с. Ruff PASS. Identity collision и durable checkpoint wiring остаются следующими открытыми пунктами независимой волны.

Identity/list checkpoint: production attach отвергает существующий material ID/дубликаты выходов до физического прогресса, выделяет stable default labels и резервирует custom labels в ObjectRow identity metadata, не CutRemnant/ledger. Одновременные pending executions не могут получить один номер; публичный manual stock и default generator учитывают pending/retired labels. На каждую identity есть immutable-geometry slot hash. POST `/cutting/executions/{ref}/output-identities` допускает versioned identity-only исправление номера до ledger, в том числе после partial progress: immutable execution/hash/размеры/резы не меняются, audit и retired old label сохраняют прослеживаемость. После учтённого физического выхода операция запрещена. GET production/detail возвращает resolved labels и identity_version.

GET executions сортирует in_progress/ready_for_confirmation раньше новых draft/stale записей ДО limit. Четыре настоящих changed-data HTTP проверки: existing parent conflict→рабочий auto retry; pending claim vs manual/default stock; два pending выполнения с одинаковым custom ID в параллельных транзакциях→один отказ, безопасный auto retry и два корректных расхода; label-only correction после первого реза с неизменным execution hash; >22 новых draft не скрывают старое in_progress при limit1. **4 PASS8.06с**, Ruff PASS. Полная независимая вторая волна сейчас выполняется на объединённом core12de692.

Финальный recheck второй волны с core12de692 и усиленным независимым race oracle55bf7e0: **17 PASS54.95с** — все независимые D1/D3/U06 сценарии, собственные identity/geometry/return и root partial-recovery inspection. Старый pre-fix FAIL и обнаруженная гонка наблюдения GET→cancel сохранены независимым проверяющим; тест теперь сверяет полный checkpoint на атомарной границе ответа cancel и доступность всех наблюдённых sealed сценариев после restart. Это не ослабление доменных guards.

В этом recheck дополнительно выявлен 1-секундный budget edge: whole_orders мог вернуть not_found, хотя complete feasible baseline уже существует. Теперь сохраняется этот проверенный вариант с явным сообщением «улучшение не найдено»; лимит не увеличен, геометрия/допуски/цели не ослаблены. Identity claim дополнительно связан с конкретной геометрией/родителем output slot перед созданием child, а не только с execution_ref.

## H1-v1 — законченный отрицательный результат, baseline сохранён

Root явно разрешил quiet compute после остановки остальных тяжёлых проверок. На HEAD `0a337a7ec1477de1a1e34e9c36da9746fa781126` выполнен неизменный протокол/source/9frozeninputs из `56ad6aa343dcaac743dbf0549393a1f201c63d36`:18 последовательных fresh native processes×20s,1worker/CPUcore11/1GiB observed ceiling. Команда: `python docs/experiments/next_cutting/compare.py --run`. Сохранено `docs/experiments/next_cutting/results/H1-v1-20261128T181430/`:18rawtrialJSON,comparison.json,RESULTS.md и отдельный verification.json. Перенастройки candidate/thresholds/inputs по ходу прогона не было.

Итог **NO_PROMOTION**:0wins/7ties/2losses,medianΔ0mm². Capacityseed29−5200mm² и на один wholeorder меньше; seed53−43600mm² (−0,3074% demand, провал заранее заданного допуска0,1%). В этих трёх capacitycase H1 действительно был exercised до выбранного результата; open/conflicts tie не приписывается H1. Все18 выбранных completeplan независимо валидны, freeoriginal≥5 и elapsed≤20s.7normalexits,11commondeadline со сохранённым in-budget incumbent; это не11normalfinished или optimal. Никакого обещанного выигрыша не получено, productionCuttingSolver не изменён.

Post-run команда `python docs/experiments/next_cutting/verify_results.py docs/experiments/next_cutting/results/H1-v1-20261128T181430`: exit0,0errors. Checker не импортирует candidate и не запускает solver: читает frozenSolveInput, replay18retainedselectedrows, пересчитываетarea/wholeorders/free, hashes source/input/rows/trial, пары/ресурсные значения/гейты. Замечание сохранено честно: conflicts29H1peak3584000bytes подозрительно низок; OSsampler пропускает ошибки запросов без rawfailurelog, поэтому1GiB — только наблюдённый ceiling, не доказанный hardOSlimit. Максимум прочих sampledpeaks400105472bytes. Этот изъян не «исправлялся» выборочным повтором и отрицательный вывод не меняет. Ранние eventlogs не содержат rows, после прогона replay возможен только для18selected; это явно указано.

Следующий шаг: root принимает research-only commit и при необходимости отправляет evidence на внешнее ревью. Quietwindow освобождено сразу по окончании; UI/EXE/общая приёмка продолжаются интегратором. H1 не включать; новое исследование требует нового заранее зафиксированного протокола. Ручные трудозамеры/чистая Windows/физическая работа этим экспериментом не подменялись.

## Core queue contention — разрешённая независимая красная регрессия

Root поручил read-only анализ и отдельно разрешил только `tests/platform/test_coordinator_contention.py` + этот status; core/solver не изменялись. На исходном C2HEAD fbd2d27 реальный SQLAlchemy/WAL/SQLite lock воспроизвёл два отказа: (1) `schedule_cards` tick не может получить BEGINIMMEDIATE → healthyfalse, тот же job остаётся queued; (2) реальный spawned worker отправил единственный result, poll уже сделал receiver.recv, BEGINIMMEDIATE занят → healthyfalse, job остаётся running без принятого result. Это доказывает локальную неисправность обработки busy, но не устанавливает причину исторического LinuxCI без exceptionlog.

Тест ставит before_cursor_execute barrier ровно на нужной границе, второе независимое sqlite3-соединение захватывает writer; authentic SQLite BUSY подтверждается handle_error по native sqlite_errorcode. Только testcheckout уменьшает busy_timeout до25ms. Lock снимается после подтверждённого failedBEGIN; ожидается выполнение того же job/result/hook один раз в неизменном35s. Ни fixture PASS, ни таймаут не подменяются. Команда `python -m pytest tests/platform/test_coordinator_contention.py -q`: **2FAIL7.28s**, оба именно "Coordinator died during authentic contention" (queued/running). Root реализует ограниченный retry только acquisition доyield и безопасные diagnostics; после его SHA повторить без изменения этих oracle. Контррегрессии body/hook/commit добавляются следующим checkpoint после появления optionalbegin_retry_seconds API.

Дополнительные контррегрессии в том же разрешённом файле: настоящий INSERT в attached SQLite под другим writer выдаёт bodyBUSY; для commit отдельно удерживается reader во втором DELETE-journal файле, допускающий INSERT, но запрещающий EXCLUSIVE COMMIT. В обоих случаях проверяются один вход в body и полный rollback main/attached изменений, даже при begin_retry_seconds=.25. Фазы подтверждены отдельным реальным probe: body statementINSERT/code5; commit после окончанияbody statementNone/code5. Новый API добавляет Pro, до его SHA эти два теста полного recheck ожидают. Самостоятельный hookBUSY test уже **1PASS6.56s** на старомcore: один вызов, nestedrollback, RESULT_PERSIST_FAILED, coordinatorhealthy. Никакого mockedSQLerror/fixturepipe нет; RuffPASS.

По явному поручению root объединён stablefix `92beb00ba8f7848c9a6cf95f6d22285eaa8c1098`; повторены ровно5 этих проверок, без параллельного повторения solver/projection/fullbackend: **5PASS**, JUnit5.090s,0skip/0errors/0failures. Команда `python -m pytest tests/platform/test_coordinator_contention.py -q --junitxml=docs/experiments/next_cutting/coordinator-contention-recheck-92beb00.xml`; XML сохранён отдельно. Оба прежних FAIL теперь проходят с теми же barriers/realSQLite/35s/oracles: tick сохраняет тот же queuedjob, poll сохраняет извлечённый result; hook один. Три body/commit/hook counterguards подтверждают отсутствие повторов и rollback частичной записи.

Read-only экспертный итог: freshSession retry ограничен failedBEGIN доединственногоyield, классификация по настоящему nativeSQLITE_BUSY/LOCKED, ContextVar policy находится только в coordinator/background thread; обычный HTTP поумолчанию не получает повторы. Успешные body/hook/commit не переигрываются.10s — softadmissionbudget плюс текущий driverbusywait, не hardwall guarantee. Stopjoin38s/явныйaliveguard не позволяют молчаdisposeengine приживомcoordinator; shutdownfinally очищает оставшиесяownedworkers приDBfailure. Diagnostic содержитphase/class безrawSQL/params. При исчерпании retry послеrecv недопустим loopcontinue с потерейvalue; текущий явныйfailedhealth с диагностикой сохраняется. Локальный bug доказан, историческая причина LinuxCI остаётся гипотезой до соответствующегоexceptionlog. Новыхfeatures/core/solverправок C2 не делал; root продолжает полнуюCI/EXEприёмку.
