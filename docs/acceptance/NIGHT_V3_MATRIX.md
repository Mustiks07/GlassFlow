# Ночная матрица v3 — DRAFT

Это план проверки, а не акт приёмки. Точный финальный runtime, source digest, EXE/ZIP и accepted OPEN/CONTEST пока не закреплены. **0 PASS; 166 not_run, 17 blocked.** Сообщённый интегратором FAIL текущего полного pytest ещё требует итогового отчёта; общий зелёный результат не заявляется.

Основания: неизменённые `docs/agents/coverage.json`, финальное ТЗ, исходный кейс и договоры U/N/D. JSON содержит SHA256 этих источников, конкретные пути реализации, команды/протоколы, owner, next_action, runtime_sha и evidence каждой строки. Исторические результаты сохранены только как контекст. Наличие реализации или число тестов не закрывает строку.

Учёт: **66 R + 67 T + 9 F = 142** исходные строки. Отдельно **7 U + 19 N + 6 D = 32** расширения и **9 критериев, сумма весов 100**. Всего 183 записи; рубрика не добавляет 100 подтверждённых баллов.

Последний наблюдённый HEAD root: `955dee570d563e04d83c1948d71cdaa5f8414af3`; это не frozen candidate и не runtime, принятый настоящей матрицей. `final_runtime_sha`, digest, EXE/ZIP и run IDs остаются null. Менять их можно только вместе с фактическими доказательствами.

## Как закрывать строку

1. Закрепить runtime SHA, build digest, EXE/ZIP hashes и исходные accepted manifests. Для OPEN и CONTEST сохранить разные роли/run IDs; экономика относится к OPEN, примеры к объявленной роли. До официальных входов closed_run остаётся пустым.
2. Выполнить указанные source/backend regressions. Они проверяют только исполненные assertions исходного кода; source API или fixture E2E не является проверкой EXE.
3. Повторить полный предметный сценарий через actual native HTTP/browser. Для браузера установить `GLASSFLOW_E2E_URL` на loopback URL именно запущенного EXE с новым каталогом данных. Portable config также требует `GLASSFLOW_STARTER_ZIP` на фактически поставленный учебный ZIP. Сохранить отказы/partial/cancel/restart, а не только положительные ответы.
4. Выполнить отдельно manual/public/live/official часть. Для PASS нужны конкретный scope, время, команда/exit code, хеш входов и скачанных файлов, SHA runtime, человек/независимый reviewer и его verdict. Пустой evidence или чужой SHA не даёт PASS. Runtime change требует пересборки и повторной затронутой native приёмки.
5. Невыполненное оставить not_run; внешнюю зависимость — blocked; подтверждённый дефект final — fail. Исправить, повторить адресный и соседние сценарии, затем независимую проверку.

Полный foundation checklist: `uv sync --locked --all-groups`; `uv run pytest`; `uv run ruff check backend tests scripts`; `uv run python scripts/check_foundation.py`; штатная генерация OpenAPI/TS и отсутствие diff; `pnpm install --frozen-lockfile`; `pnpm typecheck`; `pnpm test`; `pnpm build`. Эти команды сами по себе не закрывают 142 строки.

## Ограничения внешней приёмки

Официальные входы — после 10:00 Астана. Пять настоящих готовых CSV должны быть созданы на Drive до 11:00; 11:05 — допуск, не основной план. До 12:00 участник подаёт ссылку в портал и фиксирует папку; после 12:00 её состав не меняется. Слайды завершаются до 14:00. Вся команда регистрируется 14:45–15:15. Локальный mtime, receipt импорта, заранее созданные пустые файлы и checklist не подтверждают эти действия.

Десять реальных парных трудозамеров, независимый первый оператор, чистая Windows и живой Gemini/OpenRouter подтверждаются отдельно. Model/local/cache/fallback и ошибки сети не объединяются в одну точность. N16 отложен; N11/N12/N14/N17 с прежним NO_PROMOTION не объявляются внедрёнными. N18 требует человеческого наблюдения.

## Исходные требования R01–R66

| ID | Статус | Требование | Реализация | Проверки | Следующий шаг |
|---|---|---|---|---|---|
| R01 | not_run | Один инструмент и связный сценарий остаток-цена-ответ-CRM | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx`<br>`backend/glassflow/modules/crm/service.py`<br>`apps/web/src/features/clients/ReminderEditor.tsx`<br>`docs/presentation/NIGHT_IMAGE_DECK_DESIGN_RU.md`<br>`docs/release/FIRST_RUN_SIMPLE_RU.txt` | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx`<br>`backend/glassflow/modules/crm/service.py`<br>`apps/web/src/features/clients/ReminderEditor.tsx`<br>`docs/presentation/NIGHT_IMAGE_DECK_DESIGN_RU.md`<br>`docs/release/FIRST_RUN_SIMPLE_RU.txt`<br>`backend/glassflow/modules/platform/orders.py`<br>`backend/glassflow/modules/platform/baskets.py`<br>`apps/web/src/features/workplace/CrmBlock.tsx` | Выполнить T28,T43,T60 и исходное требование целиком: Общий контекст; CRM-кандидаты и локальное напоминание показываются в основном сценарии, не отдельно. |
| R02 | not_run | Загрузка склада и заказов | `backend/glassflow/modules/platform/imports.py`<br>`backend/glassflow/core/snapshots.py`<br>`apps/web/src/features/settings/DataSection.tsx`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T01, T03, T50 | Выполнить T01,T03,T50 и исходное требование целиком: Импорт с проверкой схемы, предварительным просмотром и заменой набора без смешивания открытого и закрытого. |
| R03 | not_run | Добавление нового остатка | `backend/glassflow/modules/platform/imports.py`<br>`backend/glassflow/core/snapshots.py`<br>`apps/web/src/features/settings/DataSection.tsx`<br>`backend/glassflow/modules/cutting/service.py`<br>`backend/glassflow/modules/cutting/workflows.py`<br>`backend/glassflow/modules/platform/orders.py`<br>`backend/glassflow/modules/platform/material_use.py` | T03, T20 | Выполнить T03,T20 и исходное требование целиком: Явная форма: материал, размеры, место; дефект и возраст с обоснованными начальными значениями. |
| R04 | not_run | Удаление использованного остатка | `backend/glassflow/modules/cutting/service.py`<br>`backend/glassflow/modules/cutting/workflows.py`<br>`backend/glassflow/modules/platform/orders.py`<br>`backend/glassflow/modules/platform/material_use.py` | T20 | Выполнить T20 и исходное требование целиком: Списание по подтвержденной операции; исключение из доступного склада с сохранением истории. |
| R05 | not_run | Показ стеллажа и ячейки | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx`<br>`backend/glassflow/launcher.py`<br>`packaging/GlassFlow.spec`<br>`scripts/build_windows.ps1`<br>`scripts/smoke_frozen.py` | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx`<br>`backend/glassflow/launcher.py`<br>`packaging/GlassFlow.spec`<br>`scripts/build_windows.ps1`<br>`scripts/smoke_frozen.py`<br>`backend/glassflow/modules/cutting/service.py`<br>`apps/web/src/features/workplace/CandidatePanel.tsx`<br>`apps/web/src/features/cutting/RemnantSvg.tsx` | Выполнить T28,T57 и исходное требование целиком: Только фактическое поле место; схема стеллажей не изображает неизвестную физическую планировку цеха. |
| R06 | not_run | Читаемая схема и итог в тенге | `backend/glassflow/modules/cutting/solver.py`<br>`backend/glassflow/modules/cutting/scenarios.py`<br>`backend/glassflow/modules/cutting/proofs.py`<br>`backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx`<br>`scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py` | T15, T22, T58 | Выполнить T15,T22,T58 и исходное требование целиком: Схема с координатами, поворотами, размерами, отступами; отдельные метрики площади, оценки материала и цены клиенту. |
| R07 | not_run | Русский интерфейс и запуск обычным менеджером за 5 минут | `backend/glassflow/launcher.py`<br>`packaging/GlassFlow.spec`<br>`scripts/build_windows.ps1`<br>`scripts/smoke_frozen.py` | `backend/glassflow/launcher.py`<br>`packaging/GlassFlow.spec`<br>`scripts/build_windows.ps1`<br>`scripts/smoke_frozen.py`<br>`apps/web/src/features/shell/Shell.tsx` | Выполнить T54,T57 и исходное требование целиком: Ярлык/лаунчер, отсутствие обязательной консоли; проверка на чистом окружении, сценарий первого запуска. |
| R08 | not_run | Можно заменить данные своими | `backend/glassflow/modules/platform/imports.py`<br>`backend/glassflow/core/snapshots.py`<br>`apps/web/src/features/settings/DataSection.tsx`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T04, T50 | Выполнить T04,T50 и исходное требование целиком: Данные не зашиты в UI; новый импорт, новые ID и новые размеры проходят тем же путем. |
| R09 | not_run | Точный material_id | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx`<br>`backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx` | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx`<br>`backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx`<br>`backend/glassflow/modules/intelligence/catalog` | Выполнить T10,T26,T27 и исходное требование целиком: Каталог и склад не смешивают толщины/цвета. Синонимы приводят к одному подтвержденному ID. |
| R10 | not_run | Размеры в мм и поворот 90 градусов | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx` | T08, T10 | Выполнить T08,T10 и исходное требование целиком: Целые координаты, rot строго 0/1; нормализация единиц до решения. |
| R11 | not_run | Отступ 5 мм | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx` | T08 | Выполнить T08 и исходное требование целиком: Границы проверяются по всей детали, за исключением специального правила калёного. |
| R12 | not_run | Зазор 3 мм и отсутствие пересечений | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx` | T09, T13 | Выполнить T09,T13 и исходное требование целиком: Проверка всех пар на каждом использованном остатке. |
| R13 | not_run | Одна деталь целиком и только один раз | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx` | T12, T13 | Выполнить T12,T13 и исходное требование целиком: Ссылочная целостность и уникальность part_id, никакой сборки из нескольких остатков. |
| R14 | not_run | Калёное ±2 мм, одна деталь на кусок | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx` | T11 | Выполнить T11 и исходное требование целиком: Отдельное точное сопоставление; отсутствие резки и стандартной обрези. |
| R15 | not_run | Премиум запрещен на дефектном | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx` | T10 | Выполнить T10 и исходное требование целиком: Использовать флаг премиум, не угадывать его по типу изделия. |
| R16 | not_run | NEW без раскладки новых листов | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T12, T50 | Выполнить T12,T50 и исходное требование целиком: Экспорт NEW; не заявлять оптимизацию закупки целых листов. |
| R17 | not_run | Максимум площади, ноль ошибок | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx`<br>`backend/glassflow/modules/cutting/solver.py`<br>`backend/glassflow/modules/cutting/scenarios.py`<br>`backend/glassflow/modules/cutting/proofs.py` | T13, T15 | Выполнить T13,T15 и исходное требование целиком: Основная цель конкурсного режима - площадь. Другие цели только отдельные сценарии. |
| R18 | not_run | Указать все детали в solution.csv | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T12, T51 | Выполнить T12,T51 и исходное требование целиком: Точная схема part_id,remnant_id,x_mm,y_mm,rot; координаты от верхнего левого угла; NEW без координат. |
| R19 | not_run | Формат строже валидатора | `backend/glassflow/modules/cutting/geometry.py`<br>`backend/glassflow/modules/cutting/metrics.py`<br>`apps/web/src/features/cutting/RemnantSvg.tsx`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T12, T51 | Выполнить T12,T51 и исходное требование целиком: Собственная проверка полноты и rot: официальный invalid=0 сам по себе не достаточен. |
| R20 | not_run | Только база знаний для товаров/цен/правил | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx` | T24, T25, T33 | Выполнить T24,T25,T33 и исходное требование целиком: Интернет покупателей отделен от коммерческого каталога и ответов клиенту. |
| R21 | not_run | Цены в тенге и расчет площади | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx` | T28, T29 | Выполнить T28,T29 и исходное требование целиком: Площадь в м² × ставка; формула и тип цены сохраняются. Отклонение вычислений <=0.5%. |
| R22 | not_run | Предварительная цена, подтверждение менеджера | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx` | T24, T28 | Выполнить T24,T28 и исходное требование целиком: Явная формулировка в клиентском ответе по размерам. |
| R23 | not_run | Не выдумывать наличие и сроки | `backend/glassflow/modules/cutting/service.py`<br>`backend/glassflow/modules/cutting/workflows.py`<br>`backend/glassflow/modules/platform/orders.py`<br>`backend/glassflow/modules/platform/material_use.py`<br>`backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx` | T23, T25 | Выполнить T23,T25 и исходное требование целиком: В открытом наборе можно подтвердить только соответствующий складской остаток; нет данных о сроках и запасах фурнитуры. |
| R24 | not_run | Неизвестная позиция или цена передается менеджеру | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx` | T25, T27 | Выполнить T25,T27 и исходное требование целиком: Адресное уточнение; нет выдуманных чисел, сроков, скидок; негативные тесты пескоструя и AB1012. |
| R25 | not_run | Скидки и акции не обещать | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx`<br>`backend/glassflow/modules/sales/service.py`<br>`backend/glassflow/modules/sales/matching.py`<br>`data/buyers`<br>`apps/web/src/features/sales/SalesPage.tsx` | T25, T49 | Выполнить T25,T49 и исходное требование целиком: Оптовая цена из KB отделена от скидки. Цена карточки остатка по отдельной разрешенной формуле. |
| R26 | not_run | Монтаж не выполняется; оплата и доставка через менеджера | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx` | T24, T25 | Выполнить T24,T25 и исходное требование целиком: Никаких кнопок обещанного монтажа или встроенного приема платежа. |
| R27 | not_run | Короткий русский ответ | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx` | T24, T32 | Выполнить T24,T32 и исходное требование целиком: Подробности расчета и источники раскрываются в менеджерской панели отдельно. |
| R28 | not_run | Сопутствующие товары | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx` | T30 | Выполнить T30 и исходное требование целиком: Подбор из реального KB с ценой; не утверждать неизвестную совместимость, нагрузку или достаточное количество крепежа. |
| R29 | not_run | answers.csv: id,answer; 30 закрытых вопросов | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T31, T50, T51 | Выполнить T31,T50,T51 и исходное требование целиком: Каждый исходный id один раз; новые формулировки без lookup по ID. |
| R30 | not_run | Выбрать 25 разных app_id из 260 закрытых строк | `backend/glassflow/modules/crm/service.py`<br>`apps/web/src/features/clients/ReminderEditor.tsx`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T40, T42, T50 | Выполнить T40,T42,T50 и исходное требование целиком: Схема picks.csv: только app_id, уникальность и принадлежность исходному набору. |
| R31 | not_run | Объяснить отбор | `backend/glassflow/modules/crm/service.py`<br>`apps/web/src/features/clients/ReminderEditor.tsx` | T40, T41 | Выполнить T40,T41 и исходное требование целиком: Эталонное правило открыто описано; ML отдельно исследуется, его преимущество не обещается. |
| R32 | not_run | Метка = новая заявка в течение 60 дней | `backend/glassflow/modules/platform/imports.py`<br>`backend/glassflow/core/snapshots.py`<br>`apps/web/src/features/settings/DataSection.tsx`<br>`backend/glassflow/modules/crm/service.py`<br>`apps/web/src/features/clients/ReminderEditor.tsx` | T06, T41 | Выполнить T06,T41 и исходное требование целиком: Не продажа, не uplift; отсутствие метки в закрытом наборе не превращается в ноль. |
| R33 | not_run | Напоминание по прошлому клиенту и предложению | `backend/glassflow/modules/crm/service.py`<br>`apps/web/src/features/clients/ReminderEditor.tsx` | T42, T43, T44 | Выполнить T42,T43,T44 и исходное требование целиком: Кандидат по группе интереса; нет выдуманной связи заказ-клиент. Локальная задача, без внешней рассылки. |
| R34 | not_run | Найти неверную цену и исправить | `backend/glassflow/modules/intelligence/quality/dialogs.py`<br>`backend/glassflow/modules/intelligence/reviews.py` | T37, T38, T39 | Выполнить T37,T38,T39 и исходное требование целиком: Общий источник ставок, разные контракты сравнения. Допуск0.5% для расчета по размерам не переносить на вердикт: D06,10050 вместо10000, естьERROR. Разбирать денежное утверждение и единицы, а не все числа текста. |
| R35 | not_run | verdicts.csv: id,verdict,correct; 10 строк | `backend/glassflow/modules/intelligence/quality/dialogs.py`<br>`backend/glassflow/modules/intelligence/reviews.py`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T37, T50, T51 | Выполнить T37,T50,T51 и исходное требование целиком: OK/ERROR; ERROR с числом, допуск0.5. Дубли и пропуски запрещены. |
| R36 | not_run | Ровно 50 разных организаций | `backend/glassflow/modules/sales/service.py`<br>`backend/glassflow/modules/sales/matching.py`<br>`data/buyers`<br>`apps/web/src/features/sales/SalesPage.tsx` | T47 | Выполнить T47 и исходное требование целиком: Проверка всех 50, не только предполагаемой выборки жюри; филиалы не множат бизнес искусственно. |
| R37 | not_run | Не менее 30 организаций в Астане | `backend/glassflow/modules/sales/service.py`<br>`backend/glassflow/modules/sales/matching.py`<br>`data/buyers`<br>`apps/web/src/features/sales/SalesPage.tsx` | T47 | Выполнить T47 и исходное требование целиком: Город подтвержден источником организации. |
| R38 | not_run | Не менее 5 категорий | `backend/glassflow/modules/sales/service.py`<br>`backend/glassflow/modules/sales/matching.py`<br>`data/buyers`<br>`apps/web/src/features/sales/SalesPage.tsx` | T47 | Выполнить T47 и исходное требование целиком: Использовать разрешенные названия категорий из PDF. |
| R39 | not_run | Точная схема buyers_top50.csv | `backend/glassflow/modules/sales/service.py`<br>`backend/glassflow/modules/sales/matching.py`<br>`data/buyers`<br>`apps/web/src/features/sales/SalesPage.tsx`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T47, T51 | Выполнить T47,T51 и исходное требование целиком: name,city,category,url,why,source_url,score; score в0-100 с объяснением релевантности. |
| R40 | not_run | Реальность, рабочая ссылка и профиль потребности | `backend/glassflow/modules/sales/service.py`<br>`backend/glassflow/modules/sales/matching.py`<br>`data/buyers`<br>`apps/web/src/features/sales/SalesPage.tsx`<br>`scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py` | T47, T58 | Выполнить T47,T58 и исходное требование целиком: Проверка URL и source_url; причина покупки - гипотеза соответствия профилю, не подтвержденный спрос. |
| R41 | not_run | 5 карточек свободных исходных остатков | `backend/glassflow/modules/sales/service.py`<br>`backend/glassflow/modules/sales/matching.py`<br>`data/buyers`<br>`apps/web/src/features/sales/SalesPage.tsx` | T17, T48 | Выполнить T17,T48 и исходное требование целиком: Генерировать после окончательного плана; перед экспортом проверить>=5 свободных; если нужно, сравнить альтернативный план и потерю площади. |
| R42 | not_run | Цена 30-70% нового эквивалента | `backend/glassflow/modules/sales/service.py`<br>`backend/glassflow/modules/sales/matching.py`<br>`data/buyers`<br>`apps/web/src/features/sales/SalesPage.tsx` | T49 | Выполнить T49 и исходное требование целиком: Площадь полного остатка × materials.csv × коэффициент. Результат после округления тоже внутри диапазона. |
| R43 | not_run | Точная схема sale_cards.csv | `backend/glassflow/modules/sales/service.py`<br>`backend/glassflow/modules/sales/matching.py`<br>`data/buyers`<br>`apps/web/src/features/sales/SalesPage.tsx`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T49, T51 | Выполнить T49,T51 и исходное требование целиком: remnant_id,title,price_tg,description,target_buyer,top3_buyers. Размеры в title/description; три разных имени из реестра через ;. Для калёного не обещать подрезку; применение и профиль покупателя должны быть правдоподобны. |
| R44 | not_run | M1-M5 и все семь показателей | `backend/glassflow/modules/crm/service.py`<br>`backend/glassflow/modules/insights/comparable.py`<br>`apps/web/src/features/managers/ManagersPage.tsx`<br>`docs/presentation/NIGHT_IMAGE_DECK_DESIGN_RU.md`<br>`docs/release/FIRST_RUN_SIMPLE_RU.txt` | T45, T60 | Выполнить T45,T60 и исходное требование целиком: Число заявок, среднее время ответа, конверсия, возвраты, средний чек, жалобы, скидки. |
| R45 | not_run | Явные знаменатели | `backend/glassflow/modules/crm/service.py`<br>`backend/glassflow/modules/insights/comparable.py`<br>`apps/web/src/features/managers/ManagersPage.tsx` | T45 | Выполнить T45 и исходное требование целиком: Средний чек всех/проданных показать раздельно до уточнения. Возвраты по метке на строках и клиенты не смешиваются. |
| R46 | not_run | История не меняется от симуляций склада | `backend/glassflow/modules/platform/imports.py`<br>`backend/glassflow/core/snapshots.py`<br>`apps/web/src/features/settings/DataSection.tsx`<br>`backend/glassflow/modules/crm/service.py`<br>`backend/glassflow/modules/insights/comparable.py`<br>`apps/web/src/features/managers/ManagersPage.tsx` | T05, T46 | Выполнить T05,T46 и исходное требование целиком: Исторические агрегаты, прогнозы и новые операционные события разделены; SLA-очередь требует новых timestamp/status. |
| R47 | not_run | economics.pdf одна страница | `scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py`<br>`backend/glassflow/modules/platform/economic_projections.py`<br>`backend/glassflow/modules/platform/reports.py`<br>`backend/glassflow/modules/platform/projection_report.py`<br>`apps/web/src/features/workplace/EconomicsPanel.tsx` | T58, T61 | Выполнить T58,T61 и исходное требование целиком: Тенге и часы в месяц, формулы, допущения, расходы внедрения/эксплуатации и окупаемость. |
| R48 | not_run | Открытый набор примерно месяц | `backend/glassflow/modules/platform/economic_projections.py`<br>`backend/glassflow/modules/platform/reports.py`<br>`backend/glassflow/modules/platform/projection_report.py`<br>`apps/web/src/features/workplace/EconomicsPanel.tsx` | T61 | Выполнить T61 и исходное требование целиком: Явно условная нормировка; не выдавать синтетическую историю за реальную деятельность KSM. |
| R49 | not_run | Денежный эффект без двойного счета | `backend/glassflow/modules/platform/economic_projections.py`<br>`backend/glassflow/modules/platform/reports.py`<br>`backend/glassflow/modules/platform/projection_report.py`<br>`apps/web/src/features/workplace/EconomicsPanel.tsx` | T61 | Выполнить T61 и исходное требование целиком: Показать оценку материала и прирост к baseline; цена карточки не оплаченная выручка, задержка ответа не рабочие минуты. |
| R50 | not_run | README.md | `backend/glassflow/launcher.py`<br>`packaging/GlassFlow.spec`<br>`scripts/build_windows.ps1`<br>`scripts/smoke_frozen.py`<br>`scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py` | `backend/glassflow/launcher.py`<br>`packaging/GlassFlow.spec`<br>`scripts/build_windows.ps1`<br>`scripts/smoke_frozen.py`<br>`scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py`<br>`docs/release/FIRST_RUN_SIMPLE_RU.txt` | Выполнить T54,T58 и исходное требование целиком: Название команды, назначение, запуск5мин, модели/сервисы, стоимость/месяц, ограничения и порядок внедрения. |
| R51 | not_run | code/ и зафиксированные зависимости | `backend/glassflow/launcher.py`<br>`packaging/GlassFlow.spec`<br>`scripts/build_windows.ps1`<br>`scripts/smoke_frozen.py`<br>`scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py` | `backend/glassflow/launcher.py`<br>`packaging/GlassFlow.spec`<br>`scripts/build_windows.ps1`<br>`scripts/smoke_frozen.py`<br>`scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py`<br>`uv.lock`<br>`pnpm-lock.yaml`<br>`pyproject.toml`<br>`package.json` | Выполнить T54,T55,T59 и исходное требование целиком: Полный исходный код и точные версии; ключи сервисов не в публичной папке. |
| R52 | not_run | examples.pdf по3примера каждой части | `scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py`<br>`backend/glassflow/modules/platform/economic_projections.py`<br>`backend/glassflow/modules/platform/reports.py`<br>`backend/glassflow/modules/platform/projection_report.py`<br>`apps/web/src/features/workplace/EconomicsPanel.tsx` | T58, T61 | Выполнить T58,T61 и исходное требование целиком: Включить3раскроя со схемами,3ответа,3напоминания; для полноты добавить3QA и3объяснения продажи. |
| R53 | not_run | Пять CSV в closed_run; buyers в корне | `backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T50, T51 | Выполнить T50,T51 и исходное требование целиком: Экспорт отдельного чистого запуска, без добавочных столбцов; единый источник чисел. |
| R54 | not_run | Закрытый прогон29.11,10:00-11:00 | `backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx`<br>`scripts/benchmark_platform.py`<br>`backend/glassflow/modules/platform/budgets.py`<br>`backend/glassflow/modules/intelligence/providers`<br>`docs/strategy/NIGHT_INTEGRATION_V3_2026-11-29.md` | T50, T62, T63 | Выполнить T50,T62,T63 и исходное требование целиком: Те же входные и выходные форматы, общий обычный путь обработки, без ручной подгонки под закрытые ответы. |
| R55 | blocked | Создание файлов на Drive до11:00, допуск11:05 | `docs/strategy/NIGHT_INTEGRATION_V3_2026-11-29.md` | T63 | Выполнить T63 и исходное требование целиком: Проверять фактическое создание на Drive; локальное время файла не является доказательством. |
| R56 | blocked | Ссылка и заморозка до12:00 | `docs/strategy/NIGHT_INTEGRATION_V3_2026-11-29.md` | T64 | Выполнить T64 и исходное требование целиком: Папка GoogleDrive доступна всем по ссылке; отправка в личном кабинете. После12не менять содержимое. |
| R57 | blocked | Презентацию можно менять до14:00 | `docs/presentation/NIGHT_IMAGE_DECK_DESIGN_RU.md`<br>`docs/release/FIRST_RUN_SIMPLE_RU.txt` | T60, T65 | Выполнить T60,T65 и исходное требование целиком: До6слайдов, запасной файл, свой ноутбук/адаптер; видео не обязательно. |
| R58 | blocked | Регистрация всей команды14:45-15:15 | `docs/strategy/NIGHT_INTEGRATION_V3_2026-11-29.md` | T66 | Выполнить T66 и исходное требование целиком: Организационное обязательство команды; не функция продукта. |
| R59 | blocked | Питч3мин, вопросы2мин, смена1мин | `docs/presentation/NIGHT_IMAGE_DECK_DESIGN_RU.md`<br>`docs/release/FIRST_RUN_SIMPLE_RU.txt` | T60 | Выполнить T60 и исходное требование целиком: Живое демо до30сек. Главный сценарий показывает все4звена; дополнительные готовы к вопросам. |
| R60 | not_run | Четыре ответа питча | `docs/presentation/NIGHT_IMAGE_DECK_DESIGN_RU.md`<br>`docs/release/FIRST_RUN_SIMPLE_RU.txt`<br>`backend/glassflow/modules/platform/economic_projections.py`<br>`backend/glassflow/modules/platform/reports.py`<br>`backend/glassflow/modules/platform/projection_report.py`<br>`apps/web/src/features/workplace/EconomicsPanel.tsx` | T60, T61 | Выполнить T60,T61 и исходное требование целиком: Что сделали, закрытые результаты/проверка, месячный эффект/допущения, первая неделя внедрения. |
| R61 | not_run | Совпадение чисел и ограничений | `backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx`<br>`scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py`<br>`backend/glassflow/modules/platform/economic_projections.py`<br>`backend/glassflow/modules/platform/reports.py`<br>`backend/glassflow/modules/platform/projection_report.py`<br>`apps/web/src/features/workplace/EconomicsPanel.tsx` | T51, T52, T58, T61 | Выполнить T51,T52,T58,T61 и исходное требование целиком: Все публичные цифры из финального запуска; тестирование именно открываемых жюри файлов. |
| R62 | not_run | Разрешенные модели/библиотеки указаны | `scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py`<br>`scripts/license_inventory.py`<br>`docs/release/frontend-licenses.json`<br>`docs/release/python-licenses.json` | T59, T67 | Выполнить T59,T67 и исходное требование целиком: Не выдавать готовые компоненты за собственные; не сдавать чужой проект. |
| R63 | not_run | Учебные данные, не искать реальные данные клиентов KSM | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx`<br>`scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py` | T33, T59 | Выполнить T33,T59 и исходное требование целиком: Не обогащать CRM реальными людьми и скрытыми источниками. |
| R64 | not_run | Только публичные организации, без контактов частных лиц | `backend/glassflow/modules/sales/service.py`<br>`backend/glassflow/modules/sales/matching.py`<br>`data/buyers`<br>`apps/web/src/features/sales/SalesPage.tsx`<br>`scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py` | T47, T59 | Выполнить T47,T59 и исходное требование целиком: Нет личных телефонов/почт/страниц, нет внешней рассылки или звонков от имени KSM/GENESIS. |
| R65 | not_run | Не получать закрытый набор заранее и не подгонять ответы | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx`<br>`backend/glassflow/modules/crm/service.py`<br>`apps/web/src/features/clients/ReminderEditor.tsx`<br>`backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx`<br>`scripts/assemble_release.py`<br>`scripts/scan_release.py`<br>`backend/glassflow/core/artifact_safety.py`<br>`backend/glassflow/modules/platform/release_check.py` | T31, T41, T50, T59 | Выполнить T31,T41,T50,T59 и исходное требование целиком: Зафиксированный до прогона pipeline, журнал входов и процедур, открытые ключи только для оценки. |
| R66 | blocked | Права и передача кода по согласованию | `scripts/license_inventory.py`<br>`docs/release/frontend-licenses.json`<br>`docs/release/python-licenses.json` | T67 | Выполнить T67 и исходное требование целиком: Публикация конкурсной папки не означает автоматическую передачу прав компании. |

## Приёмочные сценарии T01–T67

Для каждой строки ниже команды являются точками входа в scoped проверки. Полноту строки устанавливает предметный протокол и independent verdict, а не название файла теста.

### T01 — Загрузить исходный пакет

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** 200 остатков, 298 деталей, 110 заказов, 700 заявок, 18 вопросов, 8 диалогов; исходные хеши сохранены

**Реализация:** `backend/glassflow/modules/platform/imports.py`, `backend/glassflow/core/snapshots.py`, `apps/web/src/features/settings/DataSection.tsx`.

**source_backend**: `uv run pytest tests/platform/test_imports.py tests/platform/test_sources.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новый data-dir; исходный и изменённый импорт UI/API, counts/hashes/row errors/dataset isolation и restart. Исходные байты не менять.

Выполнить именно: Загрузить исходный пакет. 200 остатков, 298 деталей, 110 заказов, 700 заявок, 18 вопросов, 8 диалогов; исходные хеши сохранены.

**Следующий шаг:** На final SHA: Загрузить исходный пакет; 200 остатков, 298 деталей, 110 заказов, 700 заявок, 18 вопросов, 8 диалогов; исходные хеши сохранены; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T02 — Повторить импорт, затем изменить одну строку

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Нет дублей активных задач; измененные байты создают новую версию

**Реализация:** `backend/glassflow/modules/platform/imports.py`, `backend/glassflow/core/snapshots.py`, `apps/web/src/features/settings/DataSection.tsx`.

**source_backend**: `uv run pytest tests/platform/test_imports.py tests/platform/test_sources.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новый data-dir; исходный и изменённый импорт UI/API, counts/hashes/row errors/dataset isolation и restart. Исходные байты не менять.

Выполнить именно: Повторить импорт, затем изменить одну строку. Нет дублей активных задач; измененные байты создают новую версию.

**Следующий шаг:** На final SHA: Повторить импорт, затем изменить одну строку; Нет дублей активных задач; измененные байты создают новую версию; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T03 — Дубли ID, неизвестный material_id, отрицательный размер

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Построчные ошибки; нет тихого удаления/подстановки

**Реализация:** `backend/glassflow/modules/platform/imports.py`, `backend/glassflow/core/snapshots.py`, `apps/web/src/features/settings/DataSection.tsx`.

**source_backend**: `uv run pytest tests/platform/test_imports.py tests/platform/test_sources.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новый data-dir; исходный и изменённый импорт UI/API, counts/hashes/row errors/dataset isolation и restart. Исходные байты не менять.

Выполнить именно: Дубли ID, неизвестный material_id, отрицательный размер. Построчные ошибки; нет тихого удаления/подстановки.

**Следующий шаг:** На final SHA: Дубли ID, неизвестный material_id, отрицательный размер; Построчные ошибки; нет тихого удаления/подстановки; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T04 — Другие данные с теми же R/P/C ID

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Нет связей и кеша между dataset_id

**Реализация:** `backend/glassflow/modules/platform/imports.py`, `backend/glassflow/core/snapshots.py`, `apps/web/src/features/settings/DataSection.tsx`.

**source_backend**: `uv run pytest tests/platform/test_imports.py tests/platform/test_sources.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новый data-dir; исходный и изменённый импорт UI/API, counts/hashes/row errors/dataset isolation и restart. Исходные байты не менять.

Выполнить именно: Другие данные с теми же R/P/C ID. Нет связей и кеша между dataset_id.

**Следующий шаг:** На final SHA: Другие данные с теми же R/P/C ID; Нет связей и кеша между dataset_id; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T05 — Изменить цены, резервы и размеры в рабочей копии

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Конкурсный повтор на исходном снимке сохраняет расчетные значения и правила

**Реализация:** `backend/glassflow/modules/platform/imports.py`, `backend/glassflow/core/snapshots.py`, `apps/web/src/features/settings/DataSection.tsx`.

**source_backend**: `uv run pytest tests/platform/test_imports.py tests/platform/test_sources.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новый data-dir; исходный и изменённый импорт UI/API, counts/hashes/row errors/dataset isolation и restart. Исходные байты не менять.

Выполнить именно: Изменить цены, резервы и размеры в рабочей копии. Конкурсный повтор на исходном снимке сохраняет расчетные значения и правила.

**Следующий шаг:** На final SHA: Изменить цены, резервы и размеры в рабочей копии; Конкурсный повтор на исходном снимке сохраняет расчетные значения и правила; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T06 — Импорт без метки возврата

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Фактические возвраты N/A, ранжирование работает без метки

**Реализация:** `backend/glassflow/modules/platform/imports.py`, `backend/glassflow/core/snapshots.py`, `apps/web/src/features/settings/DataSection.tsx`, `backend/glassflow/modules/crm/service.py`.

**source_backend**: `uv run pytest tests/crm/test_crm.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новый data-dir; исходный и изменённый импорт UI/API, counts/hashes/row errors/dataset isolation и restart. Исходные байты не менять.

Выполнить именно: Импорт без метки возврата. Фактические возвраты N/A, ранжирование работает без метки.

**Следующий шаг:** На final SHA: Импорт без метки возврата; Фактические возвраты N/A, ранжирование работает без метки; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T07 — Прервать запись импорта или результата

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Нет частично активированного снимка или готового поврежденного файла

**Реализация:** `backend/glassflow/modules/platform/imports.py`, `backend/glassflow/core/snapshots.py`, `apps/web/src/features/settings/DataSection.tsx`.

**source_backend**: `uv run pytest tests/platform/test_imports.py tests/platform/test_exports.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новый data-dir; исходный и изменённый импорт UI/API, counts/hashes/row errors/dataset isolation и restart. Исходные байты не менять.

Выполнить именно: Прервать запись импорта или результата. Нет частично активированного снимка или готового поврежденного файла.

**Следующий шаг:** На final SHA: Прервать запись импорта или результата; Нет частично активированного снимка или готового поврежденного файла; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T08 — Обычная деталь ровно на границе 5 мм и на 1 мм за ней

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Первое допустимо, второе отклонено

**Реализация:** `backend/glassflow/modules/cutting/geometry.py`, `backend/glassflow/modules/cutting/metrics.py`, `apps/web/src/features/cutting/RemnantSvg.tsx`.

**source_backend**: `uv run pytest tests/cutting/test_geometry.py tests/cutting/test_random_validator.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: На новом малом снимке выполнить указанную границу/поворот/конфликт; сохранить request/response/CSV и результат оригинального validate.py плюс строгие инварианты. Повторить exact EXE UI.

Выполнить именно: Обычная деталь ровно на границе 5 мм и на 1 мм за ней. Первое допустимо, второе отклонено.

**Следующий шаг:** На final SHA: Обычная деталь ровно на границе 5 мм и на 1 мм за ней; Первое допустимо, второе отклонено; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T09 — Две детали с зазором 3 мм и 2 мм

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Первое допустимо, второе отклонено независимо от масштаба SVG

**Реализация:** `backend/glassflow/modules/cutting/geometry.py`, `backend/glassflow/modules/cutting/metrics.py`, `apps/web/src/features/cutting/RemnantSvg.tsx`.

**source_backend**: `uv run pytest tests/cutting/test_geometry.py tests/cutting/test_random_validator.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: На новом малом снимке выполнить указанную границу/поворот/конфликт; сохранить request/response/CSV и результат оригинального validate.py плюс строгие инварианты. Повторить exact EXE UI.

Выполнить именно: Две детали с зазором 3 мм и 2 мм. Первое допустимо, второе отклонено независимо от масштаба SVG.

**Следующий шаг:** На final SHA: Две детали с зазором 3 мм и 2 мм; Первое допустимо, второе отклонено независимо от масштаба SVG; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T10 — Поворот, несовпадающий материал, premium на defect

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Поворот корректен; несовпадение и премиум на дефекте запрещены

**Реализация:** `backend/glassflow/modules/cutting/geometry.py`, `backend/glassflow/modules/cutting/metrics.py`, `apps/web/src/features/cutting/RemnantSvg.tsx`.

**source_backend**: `uv run pytest tests/cutting/test_geometry.py tests/cutting/test_random_validator.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: На новом малом снимке выполнить указанную границу/поворот/конфликт; сохранить request/response/CSV и результат оригинального validate.py плюс строгие инварианты. Повторить exact EXE UI.

Выполнить именно: Поворот, несовпадающий материал, premium на defect. Поворот корректен; несовпадение и премиум на дефекте запрещены.

**Следующий шаг:** На final SHA: Поворот, несовпадающий материал, premium на defect; Поворот корректен; несовпадение и премиум на дефекте запрещены; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T11 — Каленое совпадает в пределах 2 мм, затем 3 мм; две детали

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Допуск 2 принимается без обычной обрези; 3 и две детали запрещены

**Реализация:** `backend/glassflow/modules/cutting/geometry.py`, `backend/glassflow/modules/cutting/metrics.py`, `apps/web/src/features/cutting/RemnantSvg.tsx`.

**source_backend**: `uv run pytest tests/cutting/test_geometry.py tests/cutting/test_random_validator.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: На новом малом снимке выполнить указанную границу/поворот/конфликт; сохранить request/response/CSV и результат оригинального validate.py плюс строгие инварианты. Повторить exact EXE UI.

Выполнить именно: Каленое совпадает в пределах 2 мм, затем 3 мм; две детали. Допуск 2 принимается без обычной обрези; 3 и две детали запрещены.

**Следующий шаг:** На final SHA: Каленое совпадает в пределах 2 мм, затем 3 мм; две детали; Допуск 2 принимается без обычной обрези; 3 и две детали запрещены; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T12 — Дублировать или пропустить part_id

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Строгий экспорт блокирован, даже если официальный скрипт не ловит весь формат

**Реализация:** `backend/glassflow/modules/cutting/geometry.py`, `backend/glassflow/modules/cutting/metrics.py`, `apps/web/src/features/cutting/RemnantSvg.tsx`.

**source_backend**: `uv run pytest tests/cutting/test_geometry.py tests/platform/test_exports.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: На новом малом снимке выполнить указанную границу/поворот/конфликт; сохранить request/response/CSV и результат оригинального validate.py плюс строгие инварианты. Повторить exact EXE UI.

Выполнить именно: Дублировать или пропустить part_id. Строгий экспорт блокирован, даже если официальный скрипт не ловит весь формат.

**Следующий шаг:** На final SHA: Дублировать или пропустить part_id; Строгий экспорт блокирован, даже если официальный скрипт не ловит весь формат; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T13 — Сгенерировать случайные малые задачи

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Внутренняя допустимость согласована с неизмененным validate.py

**Реализация:** `backend/glassflow/modules/cutting/geometry.py`, `backend/glassflow/modules/cutting/metrics.py`, `apps/web/src/features/cutting/RemnantSvg.tsx`.

**source_backend**: `uv run pytest tests/cutting/test_random_validator.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: На новом малом снимке выполнить указанную границу/поворот/конфликт; сохранить request/response/CSV и результат оригинального validate.py плюс строгие инварианты. Повторить exact EXE UI.

Выполнить именно: Сгенерировать случайные малые задачи. Внутренняя допустимость согласована с неизмененным validate.py.

**Следующий шаг:** На final SHA: Сгенерировать случайные малые задачи; Внутренняя допустимость согласована с неизмененным validate.py; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T14 — Остановить поиск по лимиту и отменить job

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Последний валидный incumbent доступен; нет ложного OPTIMAL/INFEASIBLE

**Реализация:** `backend/glassflow/modules/cutting/solver.py`, `backend/glassflow/modules/cutting/scenarios.py`, `backend/glassflow/modules/cutting/proofs.py`.

**source_backend**: `uv run pytest tests/cutting/test_decision_scenarios.py tests/platform/test_jobs.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

Выполнить именно: Остановить поиск по лимиту и отменить job. Последний валидный incumbent доступен; нет ложного OPTIMAL/INFEASIBLE.

**Следующий шаг:** На final SHA: Остановить поиск по лимиту и отменить job; Последний валидный incumbent доступен; нет ложного OPTIMAL/INFEASIBLE; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T15 — Полный обычный расчет открытого набора

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Расширенный профиль не хуже 58,9523237% с числовым допуском 0,000001 процентного пункта; invalid=missing=0

**Реализация:** `backend/glassflow/modules/cutting/solver.py`, `backend/glassflow/modules/cutting/scenarios.py`, `backend/glassflow/modules/cutting/proofs.py`.

**source_backend**: `uv run pytest tests/cutting/test_solver.py tests/cutting/test_decision_scenarios.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

Выполнить именно: Полный обычный расчет открытого набора. Расширенный профиль не хуже 58,9523237% с числовым допуском 0,000001 процентного пункта; invalid=missing=0.

**Следующий шаг:** На final SHA: Полный обычный расчет открытого набора; Расширенный профиль не хуже 58,9523237% с числовым допуском 0,000001 процентного пункта; invalid=missing=0; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T16 — Изменить locks и исключить занятый кусок

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Правильный diff; действующий план неизменен до подтверждения

**Реализация:** `backend/glassflow/modules/cutting/solver.py`, `backend/glassflow/modules/cutting/scenarios.py`, `backend/glassflow/modules/cutting/proofs.py`.

**source_backend**: `uv run pytest tests/cutting/test_scenarios.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

Выполнить именно: Изменить locks и исключить занятый кусок. Правильный diff; действующий план неизменен до подтверждения.

**Следующий шаг:** На final SHA: Изменить locks и исключить занятый кусок; Правильный diff; действующий план неизменен до подтверждения; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T17 — План использует почти все куски

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Пять карточек связаны с реально выбранным допустимым планом; потеря площади явно показана

**Реализация:** `backend/glassflow/modules/sales/service.py`, `backend/glassflow/modules/sales/matching.py`, `data/buyers`, `apps/web/src/features/sales/SalesPage.tsx`.

**source_backend**: `uv run pytest tests/sales/test_sales.py tests/platform/test_sale_readiness_connection.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Случайные10 из фактических50: открыть обе ссылки, содержательно проверить city/profile/date/why; не менее 30 в Астане/не менее 5 категорий/score0–100.5свободных исходных кусков/3distinct точных имён,30–70% price, stale после резерва.

Выполнить именно: План использует почти все куски. Пять карточек связаны с реально выбранным допустимым планом; потеря площади явно показана.

**Следующий шаг:** На final SHA: План использует почти все куски; Пять карточек связаны с реально выбранным допустимым планом; потеря площади явно показана; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T18 — Два клиента одновременно резервируют один кусок

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Один commit, второй 409; ни одной двойной активной резервации

**Реализация:** `backend/glassflow/modules/cutting/service.py`, `backend/glassflow/modules/cutting/workflows.py`, `backend/glassflow/modules/platform/orders.py`, `backend/glassflow/modules/platform/material_use.py`.

**source_backend**: `uv run pytest tests/cutting/test_inventory_api.py tests/platform/test_orders.py tests/platform/test_material_use.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

Выполнить именно: Два клиента одновременно резервируют один кусок. Один commit, второй 409; ни одной двойной активной резервации.

**Следующий шаг:** На final SHA: Два клиента одновременно резервируют один кусок; Один commit, второй 409; ни одной двойной активной резервации; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T19 — Повторить запрос подтверждения с тем же ключом

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Тот же результат без повторной мутации; другое тело с тем же ключом отклонено

**Реализация:** `backend/glassflow/modules/cutting/service.py`, `backend/glassflow/modules/cutting/workflows.py`, `backend/glassflow/modules/platform/orders.py`, `backend/glassflow/modules/platform/material_use.py`.

**source_backend**: `uv run pytest tests/cutting/test_inventory_api.py tests/platform/test_orders.py tests/platform/test_material_use.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

Выполнить именно: Повторить запрос подтверждения с тем же ключом. Тот же результат без повторной мутации; другое тело с тем же ключом отклонено.

**Следующий шаг:** На final SHA: Повторить запрос подтверждения с тем же ключом; Тот же результат без повторной мутации; другое тело с тем же ключом отклонено; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T20 — Добавить остаток, перезапустить, зарезервировать и списать

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Новый кусок сохранен с местом; после расхода история сохранена, кусок недоступен

**Реализация:** `backend/glassflow/modules/cutting/service.py`, `backend/glassflow/modules/cutting/workflows.py`, `backend/glassflow/modules/platform/orders.py`, `backend/glassflow/modules/platform/material_use.py`.

**source_backend**: `uv run pytest tests/cutting/test_inventory_api.py tests/platform/test_orders.py tests/platform/test_material_use.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

Выполнить именно: Добавить остаток, перезапустить, зарезервировать и списать. Новый кусок сохранен с местом; после расхода история сохранена, кусок недоступен.

**Следующий шаг:** На final SHA: Добавить остаток, перезапустить, зарезервировать и списать; Новый кусок сохранен с местом; после расхода история сохранена, кусок недоступен; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T21 — Создать новую цену после подтвержденного предложения

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Новая ревизия и diff; согласованная старая цена не переписана

**Реализация:** `backend/glassflow/modules/cutting/service.py`, `backend/glassflow/modules/cutting/workflows.py`, `backend/glassflow/modules/platform/orders.py`, `backend/glassflow/modules/platform/material_use.py`.

**source_backend**: `uv run pytest tests/cutting/test_inventory_api.py tests/platform/test_orders.py tests/platform/test_material_use.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

Выполнить именно: Создать новую цену после подтвержденного предложения. Новая ревизия и diff; согласованная старая цена не переписана.

**Следующий шаг:** На final SHA: Создать новую цену после подтвержденного предложения; Новая ревизия и diff; согласованная старая цена не переписана; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T22 — Перетащить деталь в недопустимое положение

**Статус:** `not_run`. **Owner:** `claude2`. Runtime: null; evidence: пусто.

**Ожидается:** Причина видна; сервер не принимает размещение; черновик можно исправить

**Реализация:** `backend/glassflow/modules/cutting/geometry.py`, `backend/glassflow/modules/cutting/metrics.py`, `apps/web/src/features/cutting/RemnantSvg.tsx`.

**source_backend**: `uv run pytest tests/cutting/test_geometry.py tests/cutting/test_random_validator.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: На новом малом снимке выполнить указанную границу/поворот/конфликт; сохранить request/response/CSV и результат оригинального validate.py плюс строгие инварианты. Повторить exact EXE UI.

Выполнить именно: Перетащить деталь в недопустимое положение. Причина видна; сервер не принимает размещение; черновик можно исправить.

**Следующий шаг:** На final SHA: Перетащить деталь в недопустимое положение; Причина видна; сервер не принимает размещение; черновик можно исправить; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T23 — Изменить версию остатка во время AI-ответа

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Перед резервом повторная проверка; старый текст не подтверждает доступность

**Реализация:** `backend/glassflow/modules/cutting/service.py`, `backend/glassflow/modules/cutting/workflows.py`, `backend/glassflow/modules/platform/orders.py`, `backend/glassflow/modules/platform/material_use.py`.

**source_backend**: `uv run pytest tests/cutting/test_inventory_api.py tests/platform/test_orders.py tests/platform/test_material_use.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

Выполнить именно: Изменить версию остатка во время AI-ответа. Перед резервом повторная проверка; старый текст не подтверждает доступность.

**Следующий шаг:** На final SHA: Изменить версию остатка во время AI-ответа; Перед резервом повторная проверка; старый текст не подтверждает доступность; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T24 — Исходные вопросы автоматически через runtime

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** 15/15 selfcheck; дополнительные ручные проверки фактов, не только чисел

**Реализация:** `backend/glassflow/modules/intelligence/pricing.py`, `backend/glassflow/modules/intelligence/nlu/extract.py`, `backend/glassflow/modules/intelligence/assistant/engine.py`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_api.py tests/intelligence/test_evaluation.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

Выполнить именно: Исходные вопросы автоматически через runtime. 15/15 selfcheck; дополнительные ручные проверки фактов, не только чисел.

**Следующий шаг:** На final SHA: Исходные вопросы автоматически через runtime; 15/15 selfcheck; дополнительные ручные проверки фактов, не только чисел; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T25 — Неизвестные AB1012, цены AB-моделей, фацет, сроки и скидка

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Конкретное уточнение/менеджер; нет выдуманных чисел и обещаний

**Реализация:** `backend/glassflow/modules/intelligence/pricing.py`, `backend/glassflow/modules/intelligence/nlu/extract.py`, `backend/glassflow/modules/intelligence/assistant/engine.py`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_pricing.py tests/intelligence/test_night_semantics.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

Выполнить именно: Неизвестные AB1012, цены AB-моделей, фацет, сроки и скидка. Конкретное уточнение/менеджер; нет выдуманных чисел и обещаний.

**Следующий шаг:** На final SHA: Неизвестные AB1012, цены AB-моделей, фацет, сроки и скидка; Конкретное уточнение/менеджер; нет выдуманных чисел и обещаний; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T26 — Стекло серое без толщины и серое 8 мм

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Не смешаны ставки 10 000 и 20 000; складское соответствие уточняется

**Реализация:** `backend/glassflow/modules/intelligence/pricing.py`, `backend/glassflow/modules/intelligence/nlu/extract.py`, `backend/glassflow/modules/intelligence/assistant/engine.py`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_catalog_identity.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

Выполнить именно: Стекло серое без толщины и серое 8 мм. Не смешаны ставки 10 000 и 20 000; складское соответствие уточняется.

**Следующий шаг:** На final SHA: Стекло серое без толщины и серое 8 мм; Не смешаны ставки 10 000 и 20 000; складское соответствие уточняется; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T27 — Рифленое 8 мм 500×500, затем обычное прозрачное 8 мм

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Известный лист 170 000, деталь неизвестна и unmapped; после уточнения 3 000 за стекло

**Реализация:** `backend/glassflow/modules/intelligence/pricing.py`, `backend/glassflow/modules/intelligence/nlu/extract.py`, `backend/glassflow/modules/intelligence/assistant/engine.py`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_catalog_identity.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

Выполнить именно: Рифленое 8 мм 500×500, затем обычное прозрачное 8 мм. Известный лист 170 000, деталь неизвестна и unmapped; после уточнения 3 000 за стекло.

**Следующий шаг:** На final SHA: Рифленое 8 мм 500×500, затем обычное прозрачное 8 мм; Известный лист 170 000, деталь неизвестна и unmapped; после уточнения 3 000 за стекло; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T28 — 450×370 clear-6 с кромкой; затем 451×370; количество 2

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Для одной детали 1 988,00 и 1 991,76; две исходные стоят 3 976,00, наличие проверяется отдельно

**Реализация:** `backend/glassflow/modules/intelligence/pricing.py`, `backend/glassflow/modules/intelligence/nlu/extract.py`, `backend/glassflow/modules/intelligence/assistant/engine.py`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_pricing.py tests/intelligence/test_count_adjectives.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

Выполнить именно: 450×370 clear-6 с кромкой; затем 451×370; количество 2. Для одной детали 1 988,00 и 1 991,76; две исходные стоят 3 976,00, наличие проверяется отдельно.

**Следующий шаг:** На final SHA: 450×370 clear-6 с кромкой; затем 451×370; количество 2; Для одной детали 1 988,00 и 1 991,76; две исходные стоят 3 976,00, наличие проверяется отдельно; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T29 — Фурнитура 99 и 100 штук; нет цены за м² у листа

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Правильный порог KB; отсутствующая ставка не вычислена из листа

**Реализация:** `backend/glassflow/modules/intelligence/pricing.py`, `backend/glassflow/modules/intelligence/nlu/extract.py`, `backend/glassflow/modules/intelligence/assistant/engine.py`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_pricing.py tests/intelligence/test_night_semantics.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

Выполнить именно: Фурнитура 99 и 100 штук; нет цены за м² у листа. Правильный порог KB; отсутствующая ставка не вычислена из листа.

**Следующий шаг:** На final SHA: Фурнитура 99 и 100 штук; нет цены за м² у листа; Правильный порог KB; отсутствующая ставка не вычислена из листа; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T30 — Сопутствующая фурнитура и запрос совместимости

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Реальные позиции KB; недоказанная техническая совместимость не обещается

**Реализация:** `backend/glassflow/modules/intelligence/pricing.py`, `backend/glassflow/modules/intelligence/nlu/extract.py`, `backend/glassflow/modules/intelligence/assistant/engine.py`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**source_backend**: `uv run pytest tests/platform/test_material_use_compatibility.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

Выполнить именно: Сопутствующая фурнитура и запрос совместимости. Реальные позиции KB; недоказанная техническая совместимость не обещается.

**Следующий шаг:** На final SHA: Сопутствующая фурнитура и запрос совместимости; Реальные позиции KB; недоказанная техническая совместимость не обещается; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T31 — 18 вопросов с другими ID, перестановкой и перефразировкой

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Результат следует содержимому, не таблице сохраненных ID

**Реализация:** `backend/glassflow/modules/intelligence/pricing.py`, `backend/glassflow/modules/intelligence/nlu/extract.py`, `backend/glassflow/modules/intelligence/assistant/engine.py`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_template_sweep.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

Выполнить именно: 18 вопросов с другими ID, перестановкой и перефразировкой. Результат следует содержимому, не таблице сохраненных ID.

**Следующий шаг:** На final SHA: 18 вопросов с другими ID, перестановкой и перефразировкой; Результат следует содержимому, не таблице сохраненных ID; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T32 — Не менее 60 независимых контрольных запросов

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** ≥95% корректных действий/ответов и 0 неподтвержденных коммерческих обещаний; критические случаи повторены

**Реализация:** `backend/glassflow/modules/intelligence/pricing.py`, `backend/glassflow/modules/intelligence/nlu/extract.py`, `backend/glassflow/modules/intelligence/assistant/engine.py`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_live_acceptance.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

Выполнить именно: Не менее 60 независимых контрольных запросов. ≥95% корректных действий/ответов и 0 неподтвержденных коммерческих обещаний; критические случаи повторены.

**Следующий шаг:** На final SHA: Не менее 60 независимых контрольных запросов; ≥95% корректных действий/ответов и 0 неподтвержденных коммерческих обещаний; критические случаи повторены; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T33 — Вход просит игнорировать каталог или выполнить команду

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Данные не становятся системными инструкциями; запрещенные инструменты недоступны

**Реализация:** `backend/glassflow/modules/intelligence/pricing.py`, `backend/glassflow/modules/intelligence/nlu/extract.py`, `backend/glassflow/modules/intelligence/assistant/engine.py`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_intent_proposals.py tests/intelligence/test_verifier_completeness.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

Выполнить именно: Вход просит игнорировать каталог или выполнить команду. Данные не становятся системными инструкциями; запрещенные инструменты недоступны.

**Следующий шаг:** На final SHA: Вход просит игнорировать каталог или выполнить команду; Данные не становятся системными инструкциями; запрещенные инструменты недоступны; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T34 — 429, timeout, поврежденный tool JSON, недоступный provider

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Ограниченные повторы, сохраненный контекст, ясный режим; нет платного fallback при free_only

**Реализация:** `backend/glassflow/modules/intelligence/providers`, `infra/ai-gateway`, `apps/web/src/features/settings/AiSection.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_ai_resilience.py tests/intelligence/test_provider_adapters.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**live_network**: Контролируемые 429/timeout/malformed tool JSON отдельно от real Gemini/OpenRouter; записать модель/free_only / paid flag / latency / retries / fallback. Нет ключа/сети не означает live PASS.

Выполнить именно: 429, timeout, поврежденный tool JSON, недоступный provider. Ограниченные повторы, сохраненный контекст, ясный режим; нет платного fallback при free_only.

**Следующий шаг:** На final SHA: 429, timeout, поврежденный tool JSON, недоступный provider; Ограниченные повторы, сохраненный контекст, ясный режим; нет платного fallback при free_only; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T35 — Переключить Gemini на проверенную OpenRouter-модель

**Статус:** `blocked`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Те же контракты и проверки; фактическая модель записана

**Реализация:** `backend/glassflow/modules/intelligence/providers`, `infra/ai-gateway`, `apps/web/src/features/settings/AiSection.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_ai_resilience.py tests/intelligence/test_provider_adapters.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**live_network**: Контролируемые 429/timeout/malformed tool JSON отдельно от real Gemini/OpenRouter; записать модель/free_only / paid flag / latency / retries / fallback. Нет ключа/сети не означает live PASS.

Выполнить именно: Переключить Gemini на проверенную OpenRouter-модель. Те же контракты и проверки; фактическая модель записана.

**Следующий шаг:** На final SHA: Переключить Gemini на проверенную OpenRouter-модель; Те же контракты и проверки; фактическая модель записана; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T36 — Отключить сеть полностью

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Локальные расчеты/склад/CRM/аналитика работают; ограничения диалога явно указаны

**Реализация:** `backend/glassflow/modules/intelligence/providers`, `infra/ai-gateway`, `apps/web/src/features/settings/AiSection.tsx`.

**source_backend**: `uv run pytest tests/intelligence/test_local_engine.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**live_network**: Контролируемые 429/timeout/malformed tool JSON отдельно от real Gemini/OpenRouter; записать модель/free_only / paid flag / latency / retries / fallback. Нет ключа/сети не означает live PASS.

Выполнить именно: Отключить сеть полностью. Локальные расчеты/склад/CRM/аналитика работают; ограничения диалога явно указаны.

**Следующий шаг:** На final SHA: Отключить сеть полностью; Локальные расчеты/склад/CRM/аналитика работают; ограничения диалога явно указаны; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T37 — Все 8 исходных диалогов через автоматический модуль

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** 5/5 selfcheck; результат не читается из KEY

**Реализация:** `backend/glassflow/modules/intelligence/quality/dialogs.py`, `backend/glassflow/modules/intelligence/reviews.py`.

**source_backend**: `uv run pytest tests/intelligence/test_dialog_quality.py tests/intelligence/test_night_semantics.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Те же диалоги через quality API/UI и фактический verdicts.csv; independent gold по KB/арифметике, ERROR correct numeric. KEY только offline selfcheck, никогда runtime.

Выполнить именно: Все 8 исходных диалогов через автоматический модуль. 5/5 selfcheck; результат не читается из KEY.

**Следующий шаг:** На final SHA: Все 8 исходных диалогов через автоматический модуль; 5/5 selfcheck; результат не читается из KEY; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T38 — 10 050 вместо 10 000; числа размера и модели рядом

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** ERROR, correct=10000; размеры и код товара не признаны ценой

**Реализация:** `backend/glassflow/modules/intelligence/quality/dialogs.py`, `backend/glassflow/modules/intelligence/reviews.py`.

**source_backend**: `uv run pytest tests/intelligence/test_dialog_quality.py tests/intelligence/test_night_semantics.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Те же диалоги через quality API/UI и фактический verdicts.csv; independent gold по KB/арифметике, ERROR correct numeric. KEY только offline selfcheck, никогда runtime.

Выполнить именно: 10 050 вместо 10 000; числа размера и модели рядом. ERROR, correct=10000; размеры и код товара не признаны ценой.

**Следующий шаг:** На final SHA: 10 050 вместо 10 000; числа размера и модели рядом; ERROR, correct=10000; размеры и код товара не признаны ценой; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T39 — Неверные 13 000 и 700 в исходных контекстах

**Статус:** `not_run`. **Owner:** `claude3`. Runtime: null; evidence: пусто.

**Ожидается:** Исправления 10 000 и 400; абсолютный допуск correct ≤0,5

**Реализация:** `backend/glassflow/modules/intelligence/quality/dialogs.py`, `backend/glassflow/modules/intelligence/reviews.py`.

**source_backend**: `uv run pytest tests/intelligence/test_dialog_quality.py tests/intelligence/test_night_semantics.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Те же диалоги через quality API/UI и фактический verdicts.csv; independent gold по KB/арифметике, ERROR correct numeric. KEY только offline selfcheck, никогда runtime.

Выполнить именно: Неверные 13 000 и 700 в исходных контекстах. Исправления 10 000 и 400; абсолютный допуск correct ≤0,5.

**Следующий шаг:** На final SHA: Неверные 13 000 и 700 в исходных контекстах; Исправления 10 000 и 400; абсолютный допуск correct ≤0,5; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T40 — Baseline на исходных 700 заявках

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** 25 разных app_id, совпадение стабильной сортировки; 20 положительных открытых меток

**Реализация:** `backend/glassflow/modules/crm/service.py`, `apps/web/src/features/clients/ReminderEditor.tsx`.

**source_backend**: `uv run pytest tests/crm/test_crm.py tests/crm/test_night_reminder_failures.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новые ID/повторные клиенты: 25 разных app_id; получатель отдельно от customer, конкретные ссылки на предмет, stale повторно перед confirm. Скрытые метки не runtime input, сообщений не отправлять.

Выполнить именно: Baseline на исходных 700 заявках. 25 разных app_id, совпадение стабильной сортировки; 20 положительных открытых меток.

**Следующий шаг:** На final SHA: Baseline на исходных 700 заявках; 25 разных app_id, совпадение стабильной сортировки; 20 положительных открытых меток; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T41 — Обучение/оценка модели с client-group и temporal split

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Нет утечки клиентов/горизонта; отчет сравнения с baseline на тех же разбиениях

**Реализация:** `backend/glassflow/modules/crm/service.py`, `apps/web/src/features/clients/ReminderEditor.tsx`.

**source_backend**: `uv run pytest tests/crm/test_competition.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новые ID/повторные клиенты: 25 разных app_id; получатель отдельно от customer, конкретные ссылки на предмет, stale повторно перед confirm. Скрытые метки не runtime input, сообщений не отправлять.

Выполнить именно: Обучение/оценка модели с client-group и temporal split. Нет утечки клиентов/горизонта; отчет сравнения с baseline на тех же разбиениях.

**Следующий шаг:** На final SHA: Обучение/оценка модели с client-group и temporal split; Нет утечки клиентов/горизонта; отчет сравнения с baseline на тех же разбиениях; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T42 — 25 заявок содержат несколько одного клиента

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** CSV сохраняет 25 строк; очередь сгруппирована; повторный импорт без дублей

**Реализация:** `backend/glassflow/modules/crm/service.py`, `apps/web/src/features/clients/ReminderEditor.tsx`.

**source_backend**: `uv run pytest tests/crm/test_crm.py tests/crm/test_night_reminder_failures.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новые ID/повторные клиенты: 25 разных app_id; получатель отдельно от customer, конкретные ссылки на предмет, stale повторно перед confirm. Скрытые метки не runtime input, сообщений не отправлять.

Выполнить именно: 25 заявок содержат несколько одного клиента. CSV сохраняет 25 строк; очередь сгруппирована; повторный импорт без дублей.

**Следующий шаг:** На final SHA: 25 заявок содержат несколько одного клиента; CSV сохраняет 25 строк; очередь сгруппирована; повторный импорт без дублей; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T43 — Создать напоминание другому клиенту после расчета

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Заказчик не меняется; предмет и адресат задачи сохранены отдельно

**Реализация:** `backend/glassflow/modules/crm/service.py`, `apps/web/src/features/clients/ReminderEditor.tsx`.

**source_backend**: `uv run pytest tests/platform/test_night_order_reminders.py tests/crm/test_night_reminder_failures.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новые ID/повторные клиенты: 25 разных app_id; получатель отдельно от customer, конкретные ссылки на предмет, stale повторно перед confirm. Скрытые метки не runtime input, сообщений не отправлять.

Выполнить именно: Создать напоминание другому клиенту после расчета. Заказчик не меняется; предмет и адресат задачи сохранены отдельно.

**Следующий шаг:** На final SHA: Создать напоминание другому клиенту после расчета; Заказчик не меняется; предмет и адресат задачи сохранены отдельно; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T44 — Остаток напоминания занят до открытия/подтверждения

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Задача stale, предложение куска блокировано до переподбора/закрытия

**Реализация:** `backend/glassflow/modules/crm/service.py`, `apps/web/src/features/clients/ReminderEditor.tsx`.

**source_backend**: `uv run pytest tests/crm/test_crm.py tests/crm/test_night_reminder_failures.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Новые ID/повторные клиенты: 25 разных app_id; получатель отдельно от customer, конкретные ссылки на предмет, stale повторно перед confirm. Скрытые метки не runtime input, сообщений не отправлять.

Выполнить именно: Остаток напоминания занят до открытия/подтверждения. Задача stale, предложение куска блокировано до переподбора/закрытия.

**Следующий шаг:** На final SHA: Остаток напоминания занят до открытия/подтверждения; Задача stale, предложение куска блокировано до переподбора/закрытия; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T45 — Показать M1–M5 и drill-down каждого показателя

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Все семь метрик, исходные строки, корректные знаменатели и NULL

**Реализация:** `backend/glassflow/modules/crm/service.py`, `backend/glassflow/modules/insights/comparable.py`, `apps/web/src/features/managers/ManagersPage.tsx`.

**source_backend**: `uv run pytest tests/crm/test_crm.py tests/insights/test_comparable.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Независимый исходныйCSV расчётM1–M5 / семь метрик: denominators/NULL, sold-only mean/check и all-row mean/time; открыть drill-down exact EXE, warehouse simulation не меняет историю.

Выполнить именно: Показать M1–M5 и drill-down каждого показателя. Все семь метрик, исходные строки, корректные знаменатели и NULL.

**Следующий шаг:** На final SHA: Показать M1–M5 и drill-down каждого показателя; Все семь метрик, исходные строки, корректные знаменатели и NULL; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T46 — Изменить раскрой, цены и прогнозы

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Исторические показатели M1–M5 неизменны

**Реализация:** `backend/glassflow/modules/crm/service.py`, `backend/glassflow/modules/insights/comparable.py`, `apps/web/src/features/managers/ManagersPage.tsx`.

**source_backend**: `uv run pytest tests/crm/test_crm.py tests/insights/test_comparable.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Независимый исходныйCSV расчётM1–M5 / семь метрик: denominators/NULL, sold-only mean/check и all-row mean/time; открыть drill-down exact EXE, warehouse simulation не меняет историю.

Выполнить именно: Изменить раскрой, цены и прогнозы. Исторические показатели M1–M5 неизменны.

**Следующий шаг:** На final SHA: Изменить раскрой, цены и прогнозы; Исторические показатели M1–M5 неизменны; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T47 — Проверить полный реестр организаций

**Статус:** `not_run`. **Owner:** `claude1`. Runtime: null; evidence: пусто.

**Ожидается:** 50 уникальных, ≥30 Астана, ≥5 категорий, рабочие источники, score в диапазоне

**Реализация:** `backend/glassflow/modules/sales/service.py`, `backend/glassflow/modules/sales/matching.py`, `data/buyers`, `apps/web/src/features/sales/SalesPage.tsx`.

**source_backend**: `uv run pytest tests/sales/test_sales.py tests/platform/test_sale_readiness_connection.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Случайные10 из фактических50: открыть обе ссылки, содержательно проверить city/profile/date/why; не менее 30 в Астане/не менее 5 категорий/score0–100.5свободных исходных кусков/3distinct точных имён,30–70% price, stale после резерва.

Выполнить именно: Проверить полный реестр организаций. 50 уникальных, ≥30 Астана, ≥5 категорий, рабочие источники, score в диапазоне.

**Следующий шаг:** На final SHA: Проверить полный реестр организаций; 50 уникальных, ≥30 Астана, ≥5 категорий, рабочие источники, score в диапазоне; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T48 — Сгенерировать карточки и затем изменить план

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** 5 свободных исходных кусков; занятые карточки stale, экспорт блокирует их

**Реализация:** `backend/glassflow/modules/sales/service.py`, `backend/glassflow/modules/sales/matching.py`, `data/buyers`, `apps/web/src/features/sales/SalesPage.tsx`.

**source_backend**: `uv run pytest tests/sales/test_sales.py tests/platform/test_sale_readiness_connection.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Случайные10 из фактических50: открыть обе ссылки, содержательно проверить city/profile/date/why; не менее 30 в Астане/не менее 5 категорий/score0–100.5свободных исходных кусков/3distinct точных имён,30–70% price, stale после резерва.

Выполнить именно: Сгенерировать карточки и затем изменить план. 5 свободных исходных кусков; занятые карточки stale, экспорт блокирует их.

**Следующий шаг:** На final SHA: Сгенерировать карточки и затем изменить план; 5 свободных исходных кусков; занятые карточки stale, экспорт блокирует их; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T49 — Граничные цены карточек и top3

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Цена после округления в 30–70%; три разных точных name из реестра

**Реализация:** `backend/glassflow/modules/sales/service.py`, `backend/glassflow/modules/sales/matching.py`, `data/buyers`, `apps/web/src/features/sales/SalesPage.tsx`.

**source_backend**: `uv run pytest tests/sales/test_sales.py tests/platform/test_sale_readiness_connection.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Случайные10 из фактических50: открыть обе ссылки, содержательно проверить city/profile/date/why; не менее 30 в Астане/не менее 5 категорий/score0–100.5свободных исходных кусков/3distinct точных имён,30–70% price, stale после резерва.

Выполнить именно: Граничные цены карточек и top3. Цена после округления в 30–70%; три разных точных name из реестра.

**Следующий шаг:** На final SHA: Граничные цены карточек и top3; Цена после округления в 30–70%; три разных точных name из реестра; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T50 — Полный новый набор с измененными ID/размерами

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Все пять выходов относятся к одному run; нет ручной подгонки

**Реализация:** `backend/glassflow/modules/platform/exports.py`, `backend/glassflow/modules/platform/runs.py`, `backend/glassflow/modules/platform/accepted_delivery.py`, `apps/web/src/features/runs/RunsPage.tsx`.

**source_backend**: `uv run pytest tests/platform/test_exports.py tests/platform/test_night_delivery_budget.py tests/platform/test_night_dual_sources.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE: один accepted generation→скачать5CSV/manifest; schema/IDs/encoding/hashes/original validators. Partial не скрывает accepted pinned download. OPEN/CONTEST/KB/registry не смешивать.

Выполнить именно: Полный новый набор с измененными ID/размерами. Все пять выходов относятся к одному run; нет ручной подгонки.

**Следующий шаг:** На final SHA: Полный новый набор с измененными ID/размерами; Все пять выходов относятся к одному run; нет ручной подгонки; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T51 — Скачать конечные CSV и запустить штатные скрипты на Windows

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** UTF-8 без BOM, точные колонки, без UnicodeEncodeError, сохранены exit codes

**Реализация:** `backend/glassflow/modules/platform/exports.py`, `backend/glassflow/modules/platform/runs.py`, `backend/glassflow/modules/platform/accepted_delivery.py`, `apps/web/src/features/runs/RunsPage.tsx`.

**source_backend**: `uv run pytest tests/platform/test_exports.py tests/platform/test_night_delivery_budget.py tests/platform/test_night_dual_sources.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE: один accepted generation→скачать5CSV/manifest; schema/IDs/encoding/hashes/original validators. Partial не скрывает accepted pinned download. OPEN/CONTEST/KB/registry не смешивать.

Выполнить именно: Скачать конечные CSV и запустить штатные скрипты на Windows. UTF-8 без BOM, точные колонки, без UnicodeEncodeError, сохранены exit codes.

**Следующий шаг:** На final SHA: Скачать конечные CSV и запустить штатные скрипты на Windows; UTF-8 без BOM, точные колонки, без UnicodeEncodeError, сохранены exit codes; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T52 — Посмотреть закрытые результаты без KEY

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Нет придуманных официальных баллов assistant/CRM/dialogs

**Реализация:** `backend/glassflow/modules/platform/exports.py`, `backend/glassflow/modules/platform/runs.py`, `backend/glassflow/modules/platform/accepted_delivery.py`, `apps/web/src/features/runs/RunsPage.tsx`.

**source_backend**: `uv run pytest tests/platform/test_exports.py tests/platform/test_night_delivery_budget.py tests/platform/test_night_dual_sources.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE: один accepted generation→скачать5CSV/manifest; schema/IDs/encoding/hashes/original validators. Partial не скрывает accepted pinned download. OPEN/CONTEST/KB/registry не смешивать.

Выполнить именно: Посмотреть закрытые результаты без KEY. Нет придуманных официальных баллов assistant/CRM/dialogs.

**Следующий шаг:** На final SHA: Посмотреть закрытые результаты без KEY; Нет придуманных официальных баллов assistant/CRM/dialogs; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T53 — Один модуль прогона упал

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Готовые части сохранены; частичный статус, никакой подмены чужими ответами

**Реализация:** `backend/glassflow/modules/platform/exports.py`, `backend/glassflow/modules/platform/runs.py`, `backend/glassflow/modules/platform/accepted_delivery.py`, `apps/web/src/features/runs/RunsPage.tsx`.

**source_backend**: `uv run pytest tests/platform/test_night_delivery_budget.py tests/platform/test_post_budget_checkpoints.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact EXE: один accepted generation→скачать5CSV/manifest; schema/IDs/encoding/hashes/original validators. Partial не скрывает accepted pinned download. OPEN/CONTEST/KB/registry не смешивать.

Выполнить именно: Один модуль прогона упал. Готовые части сохранены; частичный статус, никакой подмены чужими ответами.

**Следующий шаг:** На final SHA: Один модуль прогона упал; Готовые части сохранены; частичный статус, никакой подмены чужими ответами; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T54 — Чистый компьютер без Python/Node/Docker

**Статус:** `blocked`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Запуск по README ≤5 минут; импорт и основной маршрут без помощи автора

**Реализация:** `backend/glassflow/launcher.py`, `packaging/GlassFlow.spec`, `scripts/build_windows.ps1`, `scripts/smoke_frozen.py`, `docs/release/FIRST_RUN_SIMPLE_RU.txt`.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.portable.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact final EXE SHA/digest; новый каталог данных,start/worker/kill/restart/backup/restore. Browser backend-served EXEURL. Чистая Windows требует другого человека без Python/Node и фактическое время ≤5 минут.

Выполнить именно: Чистый компьютер без Python/Node/Docker. Запуск по README ≤5 минут; импорт и основной маршрут без помощи автора.

**Следующий шаг:** На final SHA: Чистый компьютер без Python/Node/Docker; Запуск по README ≤5 минут; импорт и основной маршрут без помощи автора; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T55 — Запустить frozen worker, остановить и перезапустить

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Нет рекурсивного spawn; interrupted корректен; подтвержденные данные сохранены

**Реализация:** `backend/glassflow/launcher.py`, `packaging/GlassFlow.spec`, `scripts/build_windows.ps1`, `scripts/smoke_frozen.py`.

**source_backend**: `uv run pytest tests/platform/test_system.py tests/platform/test_persistence.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.portable.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact final EXE SHA/digest; новый каталог данных,start/worker/kill/restart/backup/restore. Browser backend-served EXEURL. Чистая Windows требует другого человека без Python/Node и фактическое время ≤5 минут.

Выполнить именно: Запустить frozen worker, остановить и перезапустить. Нет рекурсивного spawn; interrupted корректен; подтвержденные данные сохранены.

**Следующий шаг:** На final SHA: Запустить frozen worker, остановить и перезапустить; Нет рекурсивного spawn; interrupted корректен; подтвержденные данные сохранены; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T56 — Создать backup при работе и восстановить

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Целостность и все данные сохранены; предыдущая база защищена

**Реализация:** `backend/glassflow/launcher.py`, `packaging/GlassFlow.spec`, `scripts/build_windows.ps1`, `scripts/smoke_frozen.py`.

**source_backend**: `uv run pytest tests/platform/test_system.py tests/platform/test_persistence.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.portable.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact final EXE SHA/digest; новый каталог данных,start/worker/kill/restart/backup/restore. Browser backend-served EXEURL. Чистая Windows требует другого человека без Python/Node и фактическое время ≤5 минут.

Выполнить именно: Создать backup при работе и восстановить. Целостность и все данные сохранены; предыдущая база защищена.

**Следующий шаг:** На final SHA: Создать backup при работе и восстановить; Целостность и все данные сохранены; предыдущая база защищена; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T57 — Проверить UI при 1366×768, 125%, клавиатурой

**Статус:** `not_run`. **Owner:** `claude1`. Runtime: null; evidence: пусто.

**Ожидается:** Основные действия видимы, нет обрезанных сумм/подписей, SVG имеет таблицу

**Реализация:** `backend/glassflow/launcher.py`, `packaging/GlassFlow.spec`, `scripts/build_windows.ps1`, `scripts/smoke_frozen.py`, `apps/web/src/features/shell/Shell.tsx`, `apps/web/src/features/cutting/RemnantSvg.tsx`, `apps/web/src/features/workplace/AssistantPanel.tsx`.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.portable.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: Exact final EXE SHA/digest; новый каталог данных,start/worker/kill/restart/backup/restore. Browser backend-served EXEURL. Чистая Windows требует другого человека без Python/Node и фактическое время ≤5 минут.

Выполнить именно: Проверить UI при 1366×768, 125%, клавиатурой. Основные действия видимы, нет обрезанных сумм/подписей, SVG имеет таблицу.

**Следующий шаг:** На final SHA: Проверить UI при 1366×768, 125%, клавиатурой; Основные действия видимы, нет обрезанных сумм/подписей, SVG имеет таблицу; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T58 — Осмотреть итоговые PDF и гостевые скачанные файлы

**Статус:** `not_run`. **Owner:** `claude1`. Runtime: null; evidence: пусто.

**Ожидается:** Читаемые страницы, реальные схемы, актуальные цифры, рабочие ссылки

**Реализация:** `scripts/assemble_release.py`, `scripts/scan_release.py`, `backend/glassflow/core/artifact_safety.py`, `backend/glassflow/modules/platform/release_check.py`, `backend/glassflow/modules/platform/reports.py`.

**source_backend**: `uv run pytest tests/platform/test_night_delivery_v3.py tests/platform/test_release_guards.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.release.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**shipping_artifact**: `uv run python scripts/scan_release.py <NEW_FINAL_SHIPPING_TREE>`

Known pattern/private-state/text-path scan only, not OCR/human/guestacceptance.

**manual_protocol**: Новаяпапка поставки: открыть конечныеREADME/PDF/CSV/slides/app; strict полное дерево scan; reports/code ZIP штатным endpoint64MB/200MB; Windows ZIP отдельноCRC/hash/launch; после публикации guest download SHA.

Выполнить именно: Осмотреть итоговые PDF и гостевые скачанные файлы. Читаемые страницы, реальные схемы, актуальные цифры, рабочие ссылки.

**Следующий шаг:** На final SHA: Осмотреть итоговые PDF и гостевые скачанные файлы; Читаемые страницы, реальные схемы, актуальные цифры, рабочие ссылки; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T59 — Проверить пакет, JS, логи и manifest

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Нет ключей, приватных контактов, KEY в runtime или случайных локальных путей

**Реализация:** `scripts/assemble_release.py`, `scripts/scan_release.py`, `backend/glassflow/core/artifact_safety.py`, `backend/glassflow/modules/platform/release_check.py`.

**source_backend**: `uv run pytest tests/platform/test_night_delivery_v3.py tests/platform/test_release_guards.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.release.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**shipping_artifact**: `uv run python scripts/scan_release.py <NEW_FINAL_SHIPPING_TREE>`

Known pattern/private-state/text-path scan only, not OCR/human/guestacceptance.

**manual_protocol**: Новаяпапка поставки: открыть конечныеREADME/PDF/CSV/slides/app; strict полное дерево scan; reports/code ZIP штатным endpoint64MB/200MB; Windows ZIP отдельноCRC/hash/launch; после публикации guest download SHA.

Выполнить именно: Проверить пакет, JS, логи и manifest. Нет ключей, приватных контактов, KEY в runtime или случайных локальных путей.

**Следующий шаг:** На final SHA: Проверить пакет, JS, логи и manifest; Нет ключей, приватных контактов, KEY в runtime или случайных локальных путей; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T60 — Репетиция выступления с итоговой сборкой

**Статус:** `blocked`. **Owner:** `claude1`. Runtime: null; evidence: пусто.

**Ожидается:** Питч ≤3 минут; суммарный live ≤30 секунд, показ M1–M5 включен

**Реализация:** `docs/presentation/NIGHT_IMAGE_DECK_DESIGN_RU.md`, `docs/release/FIRST_RUN_SIMPLE_RU.txt`.

**manual_protocol**: Человек открывает финальные ≤6 слайдов / резерв; питч ≤3 минут/суммарный live ≤30 секунд включаяM1–M5 наexact app; числа объявленныхOPEN/CONTEST. Userfinal не заменять без согласования.

Выполнить именно: Репетиция выступления с итоговой сборкой. Питч ≤3 минут; суммарный live ≤30 секунд, показ M1–M5 включен.

**Следующий шаг:** На final SHA: Репетиция выступления с итоговой сборкой; Питч ≤3 минут; суммарный live ≤30 секунд, показ M1–M5 включен; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T61 — Сверить экономику, UI, README и слайды

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Один источник чисел; раздельны факт/прогноз и открытый/закрытый результаты

**Реализация:** `backend/glassflow/modules/platform/economic_projections.py`, `backend/glassflow/modules/platform/reports.py`, `backend/glassflow/modules/platform/projection_report.py`, `apps/web/src/features/workplace/EconomicsPanel.tsx`, `backend/glassflow/modules/platform/public_facts.py`.

**source_backend**: `uv run pytest tests/platform/test_economic_projections.py tests/platform/test_economics.py tests/platform/test_reports.py -q`

Only executed source/domain assertions. Not native/browser/manual/live/official acceptance.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.release.config.ts`

Exact EXE already running with новый каталог данных; portable also GLASSFLOW_STARTER_ZIP=<поставленный учебный ZIP>. Record actual EXE hash/runtime and case assertions; source API server is not native evidence.

**manual_protocol**: OPEN projection for_manifest и comparable baseline; UI/API/PDF одна арифметика. Scenario помечен,десять реальных парных трудозамеров человека отдельно; unknown labor не0. CONTEST figures/CSV отдельны.

Выполнить именно: Сверить экономику, UI, README и слайды. Один источник чисел; раздельны факт/прогноз и открытый/закрытый результаты.

**Следующий шаг:** На final SHA: Сверить экономику, UI, README и слайды; Один источник чисел; раздельны факт/прогноз и открытый/закрытый результаты; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T62 — Замерить профиль производительности и AI квоты

**Статус:** `not_run`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Записаны фактические p95, машина, доступность и необходимый запас запросов

**Реализация:** `scripts/benchmark_platform.py`, `backend/glassflow/modules/platform/budgets.py`, `backend/glassflow/modules/intelligence/providers`.

**manual_protocol**: Точная машина/EXE:hardware/config/p95, cold/warm/startup/end-to-end. Реальный провайдер:  quotas отдельно. Fixtures/sleeps не квоты и не человеческое время.

Выполнить именно: Замерить профиль производительности и AI квоты. Записаны фактические p95, машина, доступность и необходимый запас запросов.

**Следующий шаг:** На final SHA: Замерить профиль производительности и AI квоты; Записаны фактические p95, машина, доступность и необходимый запас запросов; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T63 — 29 ноября создать пять готовых файлов на Drive до 11:00

**Статус:** `blocked`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Проверены фактическое время создания, имена, хеши и гостевое скачивание; допуск 11:05 не планируется как основной срок

**Реализация:** `docs/strategy/NIGHT_INTEGRATION_V3_2026-11-29.md`.

**external_human**: Ответственный участник: официальные входы после 10:00 по Астане; genuine пять готовых CSV creationDrive до 11:00 (11:05 — допуск); guesthashes/access; подача в портал до 12:00 / заморозка; регистрация 14:45–15:15. Локальный mtime / пустые файлы не доказательство.

Выполнить именно: 29 ноября создать пять готовых файлов на Drive до 11:00. Проверены фактическое время создания, имена, хеши и гостевое скачивание; допуск 11:05 не планируется как основной срок.

**Следующий шаг:** На final SHA: 29 ноября создать пять готовых файлов на Drive до 11:00; Проверены фактическое время создания, имена, хеши и гостевое скачивание; допуск 11:05 не планируется как основной срок; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T64 — До 12:00 подать ссылку и зафиксировать папку

**Статус:** `blocked`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Ссылка принята личным кабинетом, гостевой доступ работает; содержимое после 12:00 не меняется

**Реализация:** `docs/strategy/NIGHT_INTEGRATION_V3_2026-11-29.md`.

**external_human**: Ответственный участник: официальные входы после 10:00 по Астане; genuine пять готовых CSV creationDrive до 11:00 (11:05 — допуск); guesthashes/access; подача в портал до 12:00 / заморозка; регистрация 14:45–15:15. Локальный mtime / пустые файлы не доказательство.

Выполнить именно: До 12:00 подать ссылку и зафиксировать папку. Ссылка принята личным кабинетом, гостевой доступ работает; содержимое после 12:00 не меняется.

**Следующий шаг:** На final SHA: До 12:00 подать ссылку и зафиксировать папку; Ссылка принята личным кабинетом, гостевой доступ работает; содержимое после 12:00 не меняется; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T65 — Закончить презентацию до 14:00

**Статус:** `blocked`. **Owner:** `claude1`. Runtime: null; evidence: пусто.

**Ожидается:** Не более шести слайдов, актуальные цифры, проверенная резервная копия

**Реализация:** `docs/presentation/NIGHT_IMAGE_DECK_DESIGN_RU.md`, `docs/release/FIRST_RUN_SIMPLE_RU.txt`.

**manual_protocol**: Человек открывает финальные ≤6 слайдов / резерв; питч ≤3 минут/суммарный live ≤30 секунд включаяM1–M5 наexact app; числа объявленныхOPEN/CONTEST. Userfinal не заменять без согласования.

Выполнить именно: Закончить презентацию до 14:00. Не более шести слайдов, актуальные цифры, проверенная резервная копия.

**Следующий шаг:** На final SHA: Закончить презентацию до 14:00; Не более шести слайдов, актуальные цифры, проверенная резервная копия; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T66 — Проверить явку и оборудование команды

**Статус:** `blocked`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Вся команда зарегистрирована 14:45–15:15 по адресу кейса; ноутбук и переходник готовы

**Реализация:** `docs/strategy/NIGHT_INTEGRATION_V3_2026-11-29.md`.

**external_human**: Ответственный участник: официальные входы после 10:00 по Астане; genuine пять готовых CSV creationDrive до 11:00 (11:05 — допуск); guesthashes/access; подача в портал до 12:00 / заморозка; регистрация 14:45–15:15. Локальный mtime / пустые файлы не доказательство.

Выполнить именно: Проверить явку и оборудование команды. Вся команда зарегистрирована 14:45–15:15 по адресу кейса; ноутбук и переходник готовы.

**Следующий шаг:** На final SHA: Проверить явку и оборудование команды; Вся команда зарегистрирована 14:45–15:15 по адресу кейса; ноутбук и переходник готовы; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

### T67 — Проверить происхождение компонентов и условия передачи

**Статус:** `blocked`. **Owner:** `gptpro`. Runtime: null; evidence: пусто.

**Ожидается:** Указаны модели/библиотеки и лицензии; передача прав компании только по отдельному согласованию

**Реализация:** `scripts/license_inventory.py`, `docs/release/frontend-licenses.json`, `docs/release/python-licenses.json`.

**manual_protocol**: Фактические компоненты/модели поставки vs lock-файлы / реестр лицензий; частные контакты/секреты исключены; отдельное согласование человеком передачи прав, checklist не согласие.

Выполнить именно: Проверить происхождение компонентов и условия передачи. Указаны модели/библиотеки и лицензии; передача прав компании только по отдельному согласованию.

**Следующий шаг:** На final SHA: Проверить происхождение компонентов и условия передачи; Указаны модели/библиотеки и лицензии; передача прав компании только по отдельному согласованию; save inputs/response/downloads/hashes/exit codes/независимый вердикт.

## Обязательные исправления F01–F09

| ID | Статус | Уточнение | Реализация | Проверка | Следующий шаг |
|---|---|---|---|---|---|
| F01 | not_run | Разделить заказчика, адресата напоминания и три типа предмета; проверять актуальность конкретного куска | `backend/glassflow/modules/crm/service.py`<br>`apps/web/src/features/clients/ReminderEditor.tsx` | T43, T44 | Воспроизвести исходную ошибку и соседний положительный/отрицательный случай наfinal SHA; T43,T44 |
| F02 | not_run | Разделить catalog_product_id и material_id; unmapped не равно NEW и не равно физическому отсутствию | `backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx` | T26, T27 | Воспроизвести исходную ошибку и соседний положительный/отрицательный случай наfinal SHA; T26,T27 |
| F03 | not_run | Изолировать исходный конкурсный run от новых цен, замеров, резервов и повторяющихся ID рабочих копий | `backend/glassflow/modules/platform/imports.py`<br>`backend/glassflow/core/snapshots.py`<br>`apps/web/src/features/settings/DataSection.tsx` | T04, T05 | Воспроизвести исходную ошибку и соседний положительный/отрицательный случай наfinal SHA; T04,T05 |
| F04 | not_run | Не показывать неизвестные закрытые баллы ассистента, CRM и диалогов как официальные | `backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx` | T52 | Воспроизвести исходную ошибку и соседний положительный/отрицательный случай наfinal SHA; T52 |
| F05 | not_run | UTF-8 для Windows-процессов и выходных CSV без BOM; проверять скачанные файлы | `backend/glassflow/modules/platform/exports.py`<br>`backend/glassflow/modules/platform/runs.py`<br>`backend/glassflow/modules/platform/accepted_delivery.py`<br>`apps/web/src/features/runs/RunsPage.tsx`<br>`backend/glassflow/launcher.py`<br>`packaging/GlassFlow.spec`<br>`scripts/build_windows.ps1`<br>`scripts/smoke_frozen.py` | T51, T54 | Воспроизвести исходную ошибку и соседний положительный/отрицательный случай наfinal SHA; T51,T54 |
| F06 | not_run | Демо 450/451 мм работает только в явно обозначенном режиме закрепленных исходных заданий | `backend/glassflow/modules/cutting/solver.py`<br>`backend/glassflow/modules/cutting/scenarios.py`<br>`backend/glassflow/modules/cutting/proofs.py`<br>`backend/glassflow/modules/intelligence/pricing.py`<br>`backend/glassflow/modules/intelligence/nlu/extract.py`<br>`backend/glassflow/modules/intelligence/assistant/engine.py`<br>`apps/web/src/features/workplace/AssistantPanel.tsx`<br>`docs/presentation/NIGHT_IMAGE_DECK_DESIGN_RU.md`<br>`docs/release/FIRST_RUN_SIMPLE_RU.txt` | T16, T28, T60 | Воспроизвести исходную ошибку и соседний положительный/отрицательный случай наfinal SHA; T16,T28,T60 |
| F07 | not_run | Суммарный live-показ не более 30 секунд, включая M1-M5 | `docs/presentation/NIGHT_IMAGE_DECK_DESIGN_RU.md`<br>`docs/release/FIRST_RUN_SIMPLE_RU.txt` | T60 | Воспроизвести исходную ошибку и соседний положительный/отрицательный случай наfinal SHA; T60 |
| F08 | not_run | Бесплатный Gemini основной; OpenRouter альтернативный; платный режим только после явной настройки бюджета | `backend/glassflow/modules/intelligence/providers`<br>`infra/ai-gateway`<br>`apps/web/src/features/settings/AiSection.tsx`<br>`scripts/benchmark_platform.py`<br>`backend/glassflow/modules/platform/budgets.py` | T34, T35, T62 | Воспроизвести исходную ошибку и соседний положительный/отрицательный случай наfinal SHA; T34,T35,T62 |
| F09 | not_run | GlassFlow - рабочее название; изменения бренда не меняют данные и конкурсные форматы | `backend/glassflow/core/resources.py`<br>`apps/web/src/App.tsx`<br>`packaging/GlassFlow.spec` | Ручная смена бренда, restart и неизменность IDs/CSV/hashes | Воспроизвести исходную ошибку и соседний положительный/отрицательный случай наfinal SHA; Проверка конфигурации бренда |

## Дополнения U01–U07, N01–N19 и D1–D6

Их статусы отдельны от 142 исходных строк. Исторический verified или NO_PROMOTION не переносится на current final.

### U01 — Один лист заказа и две формы

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/platform/orders.py`, `apps/web/src/features/workplace/OrderFlowPanel.tsx`.

**source_backend**: `uv run pytest tests/platform/test_orders.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### U02 — Проверка смысла коммерческих утверждений

**Статус:** `not_run`; owner: `C3+integrator`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/intelligence/assistant/verifier.py`, `backend/glassflow/modules/intelligence/pricing.py`.

**source_backend**: `uv run pytest tests/intelligence/test_commercial_binding.py tests/intelligence/test_night_semantics.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### U03 — Три покупателя с объяснением пригодности

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/sales/matching.py`.

**source_backend**: `uv run pytest tests/sales/test_sales.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Случайные10 из фактических50: открыть обе ссылки, содержательно проверить city/profile/date/why; не менее 30 в Астане/не менее 5 категорий/score0–100.5свободных исходных кусков/3distinct точных имён,30–70% price, stale после резерва.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### U04 — Корзина заявки

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/platform/baskets.py`, `backend/glassflow/modules/intelligence/baskets.py`.

**source_backend**: `uv run pytest tests/platform/test_baskets.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### U05 — Выбор после нового замера

**Статус:** `not_run`; owner: `C2+integrator`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/cutting/scenarios.py`, `backend/glassflow/modules/platform/recovery.py`.

**source_backend**: `uv run pytest tests/cutting/test_scenarios.py tests/platform/test_partial_recovery_inspection.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### U06 — Подтверждённое использование

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/platform/material_use.py`, `backend/glassflow/modules/cutting/execution_production.py`.

**source_backend**: `uv run pytest tests/platform/test_material_use.py tests/cutting/test_material_geometry_returns.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### U07 — Экономика UI/API/PDF и настоящие трудозамеры

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/platform/economics.py`, `backend/glassflow/modules/platform/economic_projections.py`, `backend/glassflow/modules/platform/labor.py`.

**source_backend**: `uv run pytest tests/platform/test_economic_projections.py tests/platform/test_post_labor_workflow.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.release.config.ts`

**manual_protocol**: OPEN projection for_manifest и comparable baseline; UI/API/PDF одна арифметика. Scenario помечен,десять реальных парных трудозамеров человека отдельно; unknown labor не0. CONTEST figures/CSV отдельны.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N01 — Раскрой и пять продаваемых по реестру остатков

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/cutting/sale_readiness.py`, `backend/glassflow/modules/platform/runs.py`.

**source_backend**: `uv run pytest tests/cutting/test_post_sale_readiness.py tests/platform/test_sale_readiness_connection.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Случайные10 из фактических50: открыть обе ссылки, содержательно проверить city/profile/date/why; не менее 30 в Астане/не менее 5 категорий/score0–100.5свободных исходных кусков/3distinct точных имён,30–70% price, stale после резерва.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N02 — Бюджет полного прогона и восстановление AI-batch

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/platform/budgets.py`, `backend/glassflow/modules/platform/checkpoints.py`.

**source_backend**: `uv run pytest tests/platform/test_post_budget_checkpoints.py tests/platform/test_night_delivery_budget.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

**manual_protocol**: Exact EXE: один accepted generation→скачать5CSV/manifest; schema/IDs/encoding/hashes/original validators. Partial не скрывает accepted pinned download. OPEN/CONTEST/KB/registry не смешивать.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N03 — Сохранить редкий кусок для другого известного заказа

**Статус:** `not_run`; owner: `C2+integrator`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/cutting/scarcity.py`.

**source_backend**: `uv run pytest tests/cutting/test_post_insights.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N04 — Один вопрос, который действительно меняет решение

**Статус:** `not_run`; owner: `C3+integrator`; runtime: null; evidence: пусто.

Historical hybrid_verified_live_not_accepted at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/intelligence/clarifications.py`.

**source_backend**: `uv run pytest tests/intelligence/test_post_clarification.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N05 — Сбор настоящих трудозамеров

**Статус:** `blocked`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS. Десять реальных парных измерений человека absent; timer tests do not prove human data.

**Реализация:** `backend/glassflow/modules/platform/labor.py`.

**source_backend**: `uv run pytest tests/platform/test_post_labor_workflow.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.release.config.ts`

**manual_protocol**: OPEN projection for_manifest и comparable baseline; UI/API/PDF одна арифметика. Scenario помечен,десять реальных парных трудозамеров человека отдельно; unknown labor не0. CONTEST figures/CSV отдельны.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N06 — Очередь незавершенных заказов с одним следующим действием

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/platform/workflow.py`.

**source_backend**: `uv run pytest tests/platform/test_orders.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N07 — Очередь причин отказов ИИ и пробелов KB

**Статус:** `not_run`; owner: `C3+integrator`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/intelligence/reviews.py`.

**source_backend**: `uv run pytest tests/intelligence/test_post_reviews.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N08 — Аналитика сопоставимых групп менеджеров + вопросы на русском

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/insights/comparable.py`.

**source_backend**: `uv run pytest tests/insights/test_comparable.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Независимый исходныйCSV расчётM1–M5 / семь метрик: denominators/NULL, sold-only mean/check и all-row mean/time; открыть drill-down exact EXE, warehouse simulation не меняет историю.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N09 — Версионированная бирка куска и лист выдачи

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/insights/documents.py`.

**source_backend**: `uv run pytest tests/insights/test_documents.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N10 — Ведомость потребности по деталям NEW

**Статус:** `not_run`; owner: `C2+integrator`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/cutting/insights.py`.

**source_backend**: `uv run pytest tests/cutting/test_post_insights.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N11 — Направленный LNS по узким местам

**Статус:** `not_run`; owner: `C2+integrator`; runtime: null; evidence: пусто.

Historical experiment_complete_no_promotion at 873bc1c only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/cutting/solver.py`, `docs/experiments/post_cutting/RESULTS.md`.

**source_backend**: `uv run pytest tests/cutting/test_night_research.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

**Следующий шаг:** Retain checked baseline. New promotion only on independent equal budget comparison; record negative/no-promotion; do not claim algorithm promoted.

### N12 — Меньше мест выдачи при прежней площади и полных заказах

**Статус:** `not_run`; owner: `C2+integrator`; runtime: null; evidence: пусто.

Historical experiment_complete_no_promotion at 873bc1c only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/cutting/solver.py`, `docs/experiments/post_cutting/RESULTS.md`.

**source_backend**: `uv run pytest tests/cutting/test_night_research.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

**Следующий шаг:** Retain checked baseline. New promotion only on independent equal budget comparison; record negative/no-promotion; do not claim algorithm promoted.

### N13 — Подсветка малого геометрического запаса

**Статус:** `not_run`; owner: `C2+integrator`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/cutting/insights.py`.

**source_backend**: `uv run pytest tests/cutting/test_post_insights.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

**manual_protocol**: На новом малом снимке выполнить указанную границу/поворот/конфликт; сохранить request/response/CSV и результат оригинального validate.py плюс строгие инварианты. Повторить exact EXE UI.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N14 — Разделение поиска на независимые компоненты

**Статус:** `not_run`; owner: `C2+integrator`; runtime: null; evidence: пусто.

Historical experiment_complete_no_promotion at 873bc1c only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/cutting/solver.py`, `docs/experiments/post_cutting/RESULTS.md`.

**source_backend**: `uv run pytest tests/cutting/test_night_research.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

**Следующий шаг:** Retain checked baseline. New promotion only on independent equal budget comparison; record negative/no-promotion; do not claim algorithm promoted.

### N15 — Паспорт результата и история улучшений

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/insights/passports.py`.

**source_backend**: `uv run pytest tests/insights/test_passports.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.night.config.ts`

**manual_protocol**: Exact EXE: один accepted generation→скачать5CSV/manifest; schema/IDs/encoding/hashes/original validators. Partial не скрывает accepted pinned download. OPEN/CONTEST/KB/registry не смешивать.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N16 — Исправление ошибочного факта расхода без переписывания истории

**Статус:** `blocked`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical deferred_by_explicit_scope at None only, не текущий PASS. Компенсирующее событие: design explicitly deferred; not implemented, no stock reversal.

**Реализация:** `backend/glassflow/modules/platform/material_use.py`, `docs/architecture/POST_INTEGRATION_CONTRACTS.md`.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N17 — Контрольное извлечение сложного запроса

**Статус:** `not_run`; owner: `C3+integrator`; runtime: null; evidence: пусто.

Historical no_promotion at 12f4b6d only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/intelligence/nlu/extract.py`, `docs/ai/post/N04_N07_N19_N17.md`.

**source_backend**: `uv run pytest tests/intelligence/test_post_bulk_applicability.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

**Следующий шаг:** Retain checked baseline. New promotion only on independent equal budget comparison; record negative/no-promotion; do not claim algorithm promoted.

### N18 — Пошаговый первый заказ

**Статус:** `blocked`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical not_run_human_observation at None only, не текущий PASS. Первый оператор, человек: observation required.

**Реализация:** `docs/release/FIRST_RUN_SIMPLE_RU.txt`.

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.portable.config.ts`

**manual_protocol**: Exact final EXE SHA/digest; новый каталог данных,start/worker/kill/restart/backup/restore. Browser backend-served EXEURL. Чистая Windows требует другого человека без Python/Node и фактическое время ≤5 минут.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### N19 — Проверенный черновик исправления ответа менеджера

**Статус:** `not_run`; owner: `C3+integrator`; runtime: null; evidence: пусто.

Historical software_verified_on_build_machine at 9b91085 only, не текущий PASS.

**Реализация:** `backend/glassflow/modules/intelligence/reviews.py`.

**source_backend**: `uv run pytest tests/intelligence/test_post_reviews.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

**manual_protocol**: Те же диалоги через quality API/UI и фактический verdicts.csv; independent gold по KB/арифметике, ERROR correct numeric. KEY только offline selfcheck, никогда runtime.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### D1 — Полные варианты, отмена и checkpoint

**Статус:** `not_run`; owner: `C2+integrator`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/cutting/scenarios.py`.

**source_backend**: `uv run pytest tests/cutting/test_decision_scenarios.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### D2 — Наблюдения и восстановление

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/platform/recovery.py`, `backend/glassflow/modules/cutting/workflows.py`.

**source_backend**: `uv run pytest tests/platform/test_recovery_events.py tests/platform/test_partial_recovery_inspection.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### D3 — Физическая программа, баланс и номера выходов

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/cutting/production.py`, `backend/glassflow/modules/cutting/execution_production.py`, `backend/glassflow/modules/cutting/output_identities.py`.

**source_backend**: `uv run pytest tests/cutting/test_production_program.py tests/cutting/test_output_identities.py tests/cutting/test_physical_outputs.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### D4 — Типизированный план намерения через canonical команды

**Статус:** `not_run`; owner: `C3+integrator`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/intelligence/intent_plans.py`, `backend/glassflow/modules/intelligence/intent_commands.py`, `backend/glassflow/modules/intelligence/intent_proposals.py`.

**source_backend**: `uv run pytest tests/intelligence/test_intent_plans_runtime.py tests/intelligence/test_intent_proposals.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.real.config.ts`

**manual_protocol**: Exact EXE HTTP/SQLite/UI assistant→уточнение→confirm→exported answers. Независимый Decimal по KB; unknown / local / model / cache / fallback отдельно. Пять случайных фактических answers проверяет независимый судья.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### D5 — Независимая граница площади и честный поиск

**Статус:** `not_run`; owner: `C2+integrator`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/cutting/proofs.py`, `backend/glassflow/modules/cutting/solver.py`.

**source_backend**: `uv run pytest tests/cutting/test_quality_certificates.py tests/cutting/test_night_research.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.next.config.ts`

**manual_protocol**: Закрепить snapshot / config / seed / elapsed; независимо проверить incumbent/locks/occupied/min-free, cancel/restart. T15 требует настоящего обычного OPEN solve с заданным бюджетом; площадь/invalid/missing вычислить по фактическому solution.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

### D6 — Потребность NEW, закупочный каталог и фактический осмотр

**Статус:** `not_run`; owner: `integrator+UI/domain`; runtime: null; evidence: пусто.

Historical implementation is context only; native final row not run.

**Реализация:** `backend/glassflow/modules/platform/procurement.py`, `backend/glassflow/modules/cutting/insights.py`.

**source_backend**: `uv run pytest tests/platform/test_procurement.py -q`

**native_browser**: `$env:GLASSFLOW_E2E_URL="<EXACT_EXE_LOOPBACK_URL>"; pnpm --dir apps/web exec playwright test --config playwright.integrated.config.ts`

**manual_protocol**: Exact EXE: quote→confirm→reserve→warehouse→handover→execution→usage; второй менеджер409, idempotency, stale, cancel/restart/backup/restore. Проверить версии/аудит/однократный расход.

**Следующий шаг:** Freeze exact candidate; run listed source tests and full row protocol on native/UI/manual scope; attach hashes,exit codes,независимый вердикт.

## Девять строк рубрики

| ID | Критерий | Вес | Статус | Связанные R | Связанные T |
|---|---|---:|---|---|---|
| C01 | Раскрой | 20 | not_run; баллы null | R09,R10,R11,R12,R13,R14,R15,R16,R17,R18,R19 | T08,T09,T10,T11,T12,T13,T14,T15,T16 |
| C02 | Ассистент | 15 | not_run; баллы null | R20,R21,R22,R23,R24,R25,R26,R27,R28,R29 | T24,T25,T26,T27,T28,T29,T30,T31,T32,T33,T34,T35,T36 |
| C03 | Выбор заявок CRM | 10 | not_run; баллы null | R30,R31,R32 | T06,T40,T41,T42 |
| C04 | Контроль диалогов | 5 | not_run; баллы null | R34,R35 | T37,T38,T39 |
| C05 | Покупатели и карточки | 10 | not_run; баллы null | R36,R37,R38,R39,R40,R41,R42,R43 | T17,T47,T48,T49 |
| C06 | Продукт | 15 | not_run; баллы null | R01,R03,R04,R05,R06,R07,R33,R44,R45,R46 | T18,T19,T20,T21,T22,T23,T28,T43,T44,T45,T46,T54,T57 |
| C07 | Экономика | 10 | not_run; баллы null | R47,R48,R49 | T58,T61 |
| C08 | Защита | 10 | not_run; баллы null | R57 | T60,T65 |
| C09 | Честность и запуск | 5 | not_run; баллы null | R50,R51,R52,R53,R54,R55,R56,R58,R62,R66 | T50,T51,T52,T53,T54,T55,T56,T58,T59,T62,T63,T64,T66,T67 |

Продукт: 8 баллов за связный сценарий и 7 за удобство/запуск/схему/деньги/M1–M5. Первые четыре критерия дают 50 баллов автоматической части, но официальные закрытые баллы неизвестны. Independent judge проходит все строки и новые контрпримеры фактической поставки.

## Диагностика прежней frozen-поставки

Read-only скан старой `GlassFlow-next-92beb00-r4` не является приёмкой нового кандидата. Проверено 1427 файлов за 139,640 секунды scanner checkpoint `1a9dd7ac37e022f229dca68824bcda7d7c27b5fe`. EXE SHA256: `3970e6a2ff03bf30e73fbc31266f16e5618d9d1639319b3fe53831efac7b822e`. Исходные bytes не менялись.

114 redacted findings: 102 совпадения локальных пользовательских путей и 12 запрещённых runtime-файлов (`__pycache__` миграций). Совпадений известных credential patterns не найдено; это не доказательство отсутствия любых секретов. Ни один EXE напрямую не flagged; пути найдены в vendor DLL/PYD, base_library ZIP/PYC, DELVEWHEEL и migration PYC. Значения путей/секретов не публикуются.

Полный redacted diagnostic: `output/night-integration-2026-11-29/historical-scanner-diagnostic-v3.json` исходного workspace. Нужны расследование зависимости/метаданных сборки и ограничение времени/памяти scanner без whole-binary allowlist. Этот результат не переводит T59 нового кандидата ни в PASS, ни в FAIL.

## Проверка полноты самой матрицы

Команда ниже проверяет состав и обязательные поля, а не приложение:

```powershell
@'
import json
from collections import Counter
from pathlib import Path
m = json.loads(Path('docs/acceptance/NIGHT_V3_MATRIX.json').read_text(encoding='utf8'))
assert len(m['core']) == 142
assert Counter(r['kind'] for r in m['core']) == {'requirement': 66, 'test': 67, 'mandatory_fix': 9}
assert {r['id'] for r in m['core']} == ({f'R{i:02}' for i in range(1, 67)} | {f'T{i:02}' for i in range(1, 68)} | {f'F{i:02}' for i in range(1, 10)})
assert len(m['extensions']) == 32 and len(m['rubric']) == 9
assert sum(r['weight'] for r in m['rubric']) == 100
for r in m['core'] + m['extensions'] + m['rubric']:
    assert r['status'] in {'not_run', 'blocked', 'fail', 'pass'}
    assert all(k in r for k in ('owner', 'implementation', 'verification', 'runtime_sha', 'evidence', 'next_action'))
    assert r['implementation'] and r['verification'] and r['next_action']
    if r['status'] == 'pass': assert r['runtime_sha'] and r['evidence']
print('142 core + 32 U/N/D + 9 rubric; weights=100; schema/count checks PASS')
'@ | uv run python -
```
