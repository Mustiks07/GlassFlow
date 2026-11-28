# Ночная интеграция v3 — текущий статус

## Независимая приёмка 59fda7d: FAIL, исправления продолжаются

Поставляемый кандидат `59fda7de7c783e10519ecfe2f4d504c6a129ceaa`, source digest
`9ccadc2e18f7d566ea346af343e4111fa8e31327caf6acb78e8c0100d3f702ef`.
ZIP `GlassFlow-night-59fda7d.zip`: 151281640 байт, SHA256
`e686c6a7b8e128a3512e33b073aed8cb52ced041f5cf60e5578d65ad438549cc`.
Strict scan, code filenames, native SciPy/ORtools и CRC PASS. Полный ZIP загружен
через браузер (коннектор ограничен 100MiB), скачан без авторизации с Диска и
сверен побайтно. Это кандидат, **не принятая финальная версия**.

Новый настоящий OPEN: `output/night-open-final-v2`, run
`7c42f9e0-a769-4a3e-bdb2-a8027713ae03`, реестр v4. Quick5/worker1:55.8080067%;
extended600/workers7:59.0831595%, 200/298 деталей,42/110 полных заказов,
55 свободных исходных остатков,0 invalid/0 missing. Actual engine600.278s,
observer618.125s при общем660s. Строгий экспериментальный критерий engine≤600s
превышен0.278s: такой контролируемый benchmark PASS не заявляется. Принятый
операционный экспорт уложился в свой общий бюджет. GUI оставляет workers1;
README обязан различать GUI и точную команду серии. H01–H04 NO_PROMOTION.

Независимый sealedlocal90/QA30 выявил реальные дефекты:68/90 полноценных
ответов,24/30 QA; «пара» превращается в одну деталь и подтверждается, неоднозначное
«то ли одна,то ли три» выбирает3. Ошибки базиса м²/лист и новых формулировок
количества/корзины также воспроизведены. C3 Astra исправляет общие причины;
раскрытые примеры стали регрессиями. Судья запечатывает новый независимый
90/30/60 до чтения новой реализации; прежний FAIL сохраняется.

Реальная disclosed native live регрессия на59:17/17 effective,15 model-first,
2 deterministic,0 cache/fallback/reuse, профиль восстановлен. Это не отменяет
независимый FAIL. **Settled общий debit530371/1000000**, остаток469629;
новых provider calls до новой локальной приёмки нет. Ранее83.78%/94.59% FAIL
сохранены. Секреты не сохраняются в git, EXE, данных или отчётах.

Developer rehearsal200/300/30/260/10 реально отработал на59, но исходный
контроллер сохранил FAIL: требовал буквальный stem«размер» там, где ответ
просит «длину и ширину». Судья независимо признал все6 таких строк корректными.
Oracle теперь проверяет недостающие поля, явный запрос, количество и отсутствие
придуманного общего итога;18 предметных проверок PASS, включая отрицательные.
Отдельный post-hoc на прежних неизменённых CSV:24 числовых/6 уточнений/10 QA PASS;
старый native FAIL не переписан. Исправлено только UTF8-логирование контроллера.
Новая репетиция должна пройти на новой окончательной семантической сборке.

CI `46199847588` (5ba00d2) оба jobs SUCCESS. Frontend после трёх адресных
исправлений текста:42 PASS/typecheck/build PASS; asset index-DfuFrmz_.js.
Legacy92→59 predecessor native и физический crash/restore протоколы PASS,
но финальные затронутые native проверки после следующей сборки повторяются.

Следующий шаг: завершить C3 исправления, повторить раскрытые и новые sealed
проверки, собрать EXE, актуальную OPEN/репетицию/общую projectionDB, проверить
45 native browser сценариев и guest запуск; затем PDF,6 целых image-слайдов,
согласованный комплект, main без force и точный финальный CI. Официальные
закрытые входы, человеческие пары труда и чистая Windows остаются отдельными
внешними условиями; никаких fabricated PASS.

База `origin/main` после fetch: `7157484a451ba6c09aad8025ce257426d3186534`.
Ветка root: `codex/night-integration-v3`. Предыдущие main/EXE/ZIP сохранены.
План: [NIGHT_INTEGRATION_V3_2026-11-29.md](../strategy/NIGHT_INTEGRATION_V3_2026-11-29.md).

## Подготовка

- Полный v3 прочитан; TXT совпал с ZIP, SHA записаны в плане.
- Проверены 245 вложенных manifest hashes; два расхождения метаданных сохранены
  отдельно от фактов продукта. Контекст извлечён в собственный ignored каталог.
- Исходный PDF прочитан: 15 страниц, SHA256
  `7a1e1b2cf3f0b88738f5a04c69a936691b2f2305ae6bcaf320e5effa8ae04d03`.
  Текст совпал с analysis/case_extracted.txt после удаления технических PAGE-маркеров
  и пробелов. Первое сравнение без удаления маркеров не прошло; байты PDF неизменны.
- `uv sync --locked --all-groups`: exit0, свежая собственная .venv.
- Независимый GPT‑6.2 Astra фиксирует новый gold до реализации. Ответы разработчикам
  не передаются; модель и ограничение общей файловой системы фиксируются.
- Переданы вопросы о владельце утренней сдачи/Диске, 50 образцах и людях для проверки.
  Код и остальные проверки не зависят от ожидания ответа.

Следующий шаг: завершить чтение актуальных источников/ТЗ, получить sealed checkpoint,
запустить три непересекающиеся реализации; воспроизвести BUG‑08 на исходном коде.
13 семейств ещё не проверены на этой ночной версии; исторический FAIL/PASS не
переносится автоматически. Общая и конкурсная приёмка пока не объявлены.

## Первые воспроизведения и распределение

Полный v3, исходный PDF (все15 страниц), ТЗ §1–50 и архитектурные договоры прочитаны.
Новый независимый экзамен sealed29.11.2026 02:03:58 UTC+5, base7157484,
SHA256 `e28885f1dc8d4f081cc49200a2656032832ebf64d68f5bfb4a37fad16ca21cd5`.
90 запросов/30 QA/13 BUG-векторов/20 разных геометрий; ответы и seeds у отдельного
экзаменатора, разработчикам не переданы. Публичный checkpoint3e0ede7.

Работают /root/night_cutting и /root/night_semantics на GPT‑6.2 Astra;
/root/night_product — наследуемая модель интегратора. До исправлений C2 получил
6FAILED/2PASS по всем четырём своим BUG; C3 подтвердил5ошибокQAиз10 и4неверно
подтверждаемых запроса. Platform воспроизвёл чужую альтернативу/stale queue/UI422.
Отдельно root выполнил probe_dual_provenance_portable.py, exit0: контрольOPEN+OPEN
coherent=true; другая настоящая репетиция с прежней OPEN-экономикой coherent=false,
assembler ValueError. Это воспроизведение дефекта, не приёмка исправления.

Пользователь подтвердил:50 образцов в кабинете недоступны, кнопки нет; их изучение
blocked_no_access, остальные задачи продолжаются. Диск подключён реальным connector:
предоставленная папка Vtiposhniki доступна, при первом listing пуста; запись разрешена
пользователем. Секреты/личные данные владельца в отчёт или поставку не копируются.
GoogleDrive URL указан в утреннем handoff, официальные CSV до10:00 не создаются.

Пользователь добавил отдельную презентацию: сначала концепция с GPT‑6.2 Astra,
затем ≤6 полностью сгенерированных слайдов с текстом и композицией внутри imagegen.
Прежние финальные материалы не заменяются. Акцент на сильных подтверждённых
результатах, условная экономика маркируется сценарием, open не переименовывается
в closed. Отдельный автор /root/night_pitch_design готовит концепцию и prompts;
он не является независимым судьёй. C3 временно освободил слот после чистого
checkpoint b8aa5db, возвращается для live/приёмочных исправлений. Платный режим off.

Следующий точный шаг: объединить первые correctness checkpoints, зарегистрировать
additive area-proof/accepted delivery, реализовать двухисточниковую проверку,
перегенерировать DTO-схемы и подготовить ранний проверяемый EXE. Исследовательские
benchmark ещё не запускались, строгий CPU pilot требует отдельного тихого окна.

## Интегрированные correctness checkpoints

C2 до74021da: ownership409 до мутации; D1 сохранённый witness; H04 bound и
feasible witness разделены, cache привязан к снимку. Research opt-in, NO_PROMOTION.
C3 b8aa5db: количество/единицы/товарная цена, неизвестные услуги total=null,
предметные QA; live не принят. Product af78519: scoped reminders, реальное
совместимое стекло, rebind, независимый cutting improvement и pinned download.

Root BUG08: отдельный ReleaseDescriptor, OPEN/CONTEST manifests, экономика только
OPEN, разные orders/registry разрешены с их собственными bytes; common runtime,
materials/KB обязательны. API проверяет OPEN по доверенному accepted passport в БД,
не по утверждению архива. Нормальный 404/409 даёт mismatch; 5xx не маскируется.
14 targeted dual-source regressions PASS; вместе с legacy release/public facts
16 PASS до добавления трёх resolver error tests (они включены в14).
Ruff PASS, foundation PASS (14 immutable inputs,66R/67T); DTO OpenAPI/TS regenerated.
Полный pytest ещё running; эти тесты не означают EXE/конкурсную приёмку.

Презентация: Astra concept NIGHT_IMAGE_DECK_DESIGN_RU.md; первая обложка создана
целиком встроенным imagegen (включая текст), просмотрена, PNG сохранён отдельно
output/night-presentation-v3/slide-01.png. Пользовательские финальные deck не изменены.
Следующий шаг: полный тестовый результат, shipping dual assembler/T59, ранний EXE,
независимые проверки точной новой версии. Официальный CLOSED/трудозамеры not_run.

## Интеграционные регрессии и исправление методики проверки

Первый общий pytest диагностически выявил25FAILED. Он шёл одновременно с
изменениями root runtime-файлов: parent/child source_digest могли различаться,
поэтому checkpoint от другого поколения корректно отвергался. Это ошибка организации
проверки, не доказательство сбоя сохранения результатов. Окончательный общий прогон
выполняется только после заморозки исходников без параллельной интеграции.
Raw assert output сохранён internally .qa/night-checks/full-first-failures.log.

Свежий неизменённый platform-repeat02:36tests,34PASS/2FAIL, оба FAIL из synthetic
fixture, которая необоснованно утверждала validated для каждого прежнего сценария.
Fixture теперь явно объявляет validated только для intended pending-improvement;
исходные отрицательные проверки сохранены. Затем dependency+night-order17PASS.
Authority-repeat:27PASS (HTTP/SQLite, очередь, issued PDF, recovery и повторы).

Реальная дополнительная интеграционная ошибка: workflow и warehouse PDF всё ещё
хешировали alternatives вместе с выбранным обязательством. Они переведены на общий
same_authoritative_facts (проверяет и прежний saved seal, и неизменность выбранных
фактов). Новая проверка меняет чужую альтернативу, после чего queue и issued PDF
остаются действующими; контроль выбранной версии/владельца не ослаблен. Recovery
с неизменным выбранным заказом resolved вместо ложного stale; существующие тесты
реального изменения размера/резерва остаются.

C2 e6ca46e (root e2bc827): исходный неизменённый T16 сначалаFAIL, затемPASS;
геометрически невозможный закреплённый поворот отклоняется общим validator.
Измерительный test теперь пишет только tmp_path; свежий прежний timing сохранён
отдельно .qa, исторический tracked JSON восстановлен после проверки происхождения.
C3 e677f59 (root372f780): standard sale unit/SKU features/тире количества/brand
boundary исправлены по свежим регрессиям; полный intelligence ещё завершается.

Новый сценарий экономики сохранён отдельным NIGHT_V3_SCENARIO_ASSUMPTIONS.json:
внедрение20условныхчасов×2500,поддержка2×2500 с составом работ и датой внутренней
гипотезы. Это не реальный труд, рыночная котировка или смета KSM. Прежние финальные
материалы не изменены. Четыре PNG-слайда готовы целиком imagegen, числа ожидают
финального OPEN. Matrix183строкиDRAFT (142core+32U/N/D+9rubric), ещё не приёмка.

## Ранний проверенный EXE и первый ночной live

Ранний frozen runtime b2df5f1: PyInstaller133.64s, source/assets зафиксированы в
_internal/glassflow/build-info.json. EXE SHA256
8833291f04b164eca2537d7cf7af4feb68da7dcd90ba96b81aa069e11a1778a8.
Полная копия сохранена отдельно output/night-native-first-b2df5f1 до будущей пересборки.
Strict scan:0findings; native child: SciPy2/ORtoolsOPTIMAL2. smoke_frozen именно
этогоEXE: actualC2/C3/order/basket/U06/economics, persistence и backup/restorePASS
на машине сборки (не cleanWindows/не человеческая приёмка). Raw .qa/night-checks/
first-native-*.json/log. Все code filenames в PYZ/base_library проверены отдельным
packaging/check_code_filenames.py. Проверка окончательного EXE после изменений
повторяется, ранний smoke не переносится автоматически.

T59: native PE-диагностика нормализуется только в отдельных stagedкопиях86точных
unsigned upstreamfiles с input/outputSHA, контролем relocation/длины/executable
sections/checksum. Старые поставки и installedwheels не меняются. Миграции .py only,
bytecode не пишется в frozen runtime. Никакого wholebinary whitelist. Общий scanner
с теми же114historicalfindings ускорен139.640→13.016s;134focusedPASS. Это диагностика
старой поставки, её отсутствие проблем не утверждается. Новая ранняя поставка0.

Первый ночной Terra live реально выполнен на690семантике:37cases/43turns,82success
provider calls,37/37effectively correct,37llm_tools turns/6fallbackturns;
31/37полностьюmodelcases=83.78%,FAIL<95. Скрытыхunsupportedshown0, paidfalse,
cache0; p50 9906ms/p95 14234ms includesqueue/среду сборки. Кумулятивнаявыданнаяквота
226270 из cap1000000. Provider был доступен; причина не отсутствие ключа.
Raw .qa/night-terra-live-01; токен никогда не сохранялся в файлы/репозиторий.
Доказанный falsepositive: price-word+8мм ошибочно unboundcommercial при правильном
сообщении об отсутствующейставке. C3готовит genericboundedrepair с прежнимverifier,
с сохранением rejectedsubmitвtrace; никаких новыхliveвызовов им не производится.
Следующий реальныйцикл должен продолжить prior-debit226270, не сбрасывать cap.
LiveAI не объявлен принятым, эффективный гибрид отделён от модели.

Семантическийfrozen690:513PASS/3штатныхSKIP, включая9budgettests; локальные
extended96/96 иholdout36/36,0unsupported. Rootdeliverycurrent52PASS.
Judgereadonlyнашёл возможную потерюUIссылкиrun при чистомlocalStorage/новомпорте;
product повторяетнастоящимбраузером иисправитserverdiscovery приподтверждении.
Independent sealed gold пока не выполнен. ФинальныеOPEN/новаяrehearsal/PDF/Drive
и mainpush ещёвпереди. Общаярабочая/полнаяконкурснаяприёмкиразделены.

## Подготовка окончательной заморозки

Strict pilot:20запусков/10пар,5разныхгеометрий,2solverseed,одноядрои20sсквозноголимита.
Все10парравны,0missing/invalid, median gain0pp,NO_PROMOTION (dee70ef/root8131f97).
Полные600s/внешнийholdoutдляалгоритмовневыдавалисьзаэтотpilot. Workersсами измерили
CPU/RAM; supervisorвиделvenvlauncher, этаоговорка сохранена вrawreport.

Discoveryизновогобраузера/порта реальноFAIL→fix0ff+a0e: serverdataset-scopedlist,
старыйacceptedвиденприnewpartial,6CSV+ZIPhashes,foreigndatasetнеподставляется,
искусственноеprivateповреждениеbytesдаёт409безcachedready. H04подключёнкUI:
явныйфоновыйbudget/job/cancel,послеcompletedпоказываетсятолькоканоническийGET,
результатworkerнеподменяетfeasible/optimal. Production2E2EPASS;root42frontendPASS,
typecheck/buildPASS. ПоследнийUIassetindex-DM0qx28d.js, исходники далее не меняются
во времяполногоpytest. Дефолтобщегобюджета900s/reserve60вмещаетrequested600s.

Live02на641:37/37effective,35/37model=94.59%FAIL<95,2fallback(E031missingedge8rate),
0unsupportedshown. Общийсовокупныйрасходпослеобоихциклов446443из1000000.
Providerдоступен,paidfalse. Новое6911(rootf3f3f1f)сверяетполныйlocal/modelpricing
и делаетоднуboundedrepairтойжеcanonicalquoteбезослабленияverifier. На533PASS/3SKIP
frozenintelligence этоещёнефинальныйlivePASS. Следующаяреальнаяоценка:настоящий
EXEcriticalrepeats иsealed60/70turns с остаточнымcap,неповторятьполные37втретийраз.

Интерпретаторподписанв .python-versionточно3.12.11. CI/buildиспользуютименно
uv0.8.17managedPython,каклокальныепроверенные86nativeinputs,вместоdrifting
setup-pythonruntime. Build-infoпиниттакжеинтерпретатор/spec/entrypoint/nativecatalog.
РеестрпокупателейиутренняяинструкциявключенывWindowsZIP. Rehearsalможетскопировать
толькочистоостановленнуюprivateOPENБДсexportsвновыйпуть:проверяетсяintegrity,
нетlaunch/pendingrestore/WAL,совпадаютruntimehashиbytesисходникадопослекопии;
исходнаяБДнеизменяется.10generator/seedchecksPASS. Этопозволяетчестнуюприёмку
двухacceptedисточниковв одной БД,неподменяячужойpassport.

Следующий шаг: полный pytestназамороженномкоде, окончательныйEXE, новыйOPENи
репетиция,независимыйsealed90/30/60и45nativebrowser,PDF/6image-слайдов,Диск/guest,
проверкаточногоmainCI. ИтоговыхофициальныхCSV/человеческихизмеренийнет.

## Финальная проверка перед сборкой

Полный замороженный исходный код 1a0d65f: 1147 PASS, 4 штатных SKIP,
0 ошибок; JUnit .qa/night-checks/full-frozen-01.xml, 817.686 секунды.
Оба задания CI для 1a0d65f успешны: run 46197667122.
После исправления совместимости старых заказов (4192d0b) 48 затронутых
проверок PASS (.qa/night-checks/post-upgrade-targeted.xml), Ruff PASS.
Эти результаты не заменяют повторную проверку окончательного EXE.
Контроллер финальной серии получает уже принятые байты через accepted-result;
повторный экспорт для скачивания не запускается. Исторические результаты,
проваленные live-оценки и исходные материалы сохранены отдельно.
Следующий шаг: окончательная сборка, независимый sealed экзамен точных байтов,
новые OPEN/репетиция, native/browser/legacy upgrade и гостевые артефакты.
