# Независимое read-only ревью артефактов runtime 92beb00

29 ноября 2026, Asia/Qyzylorda. Прочитаны существующие root артефакты по абсолютному пути `C:/Users/User/Documents/ChatGPT/GlassFlow-next-stage-integration/docs/release/next-stage/runtime-92beb00/`. Проверяющий не запускал приложение, solver, модель, benchmark или native/browser tests; исходные артефакты не изменялись. Собственный JSON-пересчёт создан отдельно **до начала** объявленного root quiet window.

## Байты и общий runtime

- Фактический EXE SHA256: `3970e6a2ff03bf30e73fbc31266f16e5618d9d1639319b3fe53831efac7b822e` — совпал с physical и smoke.
- Build commit: `92beb00ba8f7848c9a6cf95f6d22285eaa8c1098`.
- Source digest: `81f440abd90e59f5598e002a5928c70ad565226497e99d4267632a9dfa3a95ab` — независимо пересчитан по полному build-info map; все **196** исходных/asset файлов совпали побайтно с root tree. Проверены и фактически упакованные CSS/JS.
- Physical/protocol/browser build-info целиком совпадают с actual stamp; smoke содержит тот же commit/digest. Бинарник не распаковывался для обратного доказательства компиляции: проверены его байтовая идентичность, stamp и исходный fingerprint.
- Изменений `inputs/` и `docs/specification/` между сохранённой базой e2694e9 и runtime92 не найдено.

## Физический протокол и два поколения

Physical v1 успешно проверен, но его `first_generation_child` является **ранним** available/version0 snapshot. Второй receipt уже подтверждает последующий расход этого ребёнка. Суммировать оба поколения как одновременный доступный запас неверно. Старый отчёт сохранён; новый `physical-r2/report.json` явно разделяет создание и финальное состояние.

В r2 исходный ребёнок после создания available, в конце **consumed/version3**; внук в конце **available/version0**. Версия первого ребёнка увеличена также регистрацией его выходов после второго U06. Два canonical receipt hashes независимо пересчитаны и совпали; usage IDs уникальны, summary подтверждает ровно два расхода, площади/оценки совпадают с суммой записей.

Независимый replay сохранённых операций при явно введённом kerf=2 дал:

| Состав первого родителя | Площадь, мм² |
|---|---:|
| Родитель 857×613 | 525 341 |
| Изготовленная первая деталь | 713 |
| Первый пригодный ребёнок 819×613 | 502 047 |
| Потери модели резов | 2 576 |
| Остальные неприписанные пригодному ребёнку участки | 20 005 |

Для второго поколения: 502 047 = деталь357 + внук432 947 + неразобранный остаток68 743. Оба уровня сохраняют баланс; ancestor и descendant не считаются одновременно складским запасом. Неразобранный остаток второго исполнения не выдаётся за измеренный пропил/отход или денежную экономию.

Partial history до forced owned-process-tree stop, после restart и после backup/restore совпала целиком. R2 harness SHA `e2054b01541485a7deb29160ff52053bbbec373792bd8cad39bfb72c4dd1018a` совпал с прочитанным скриптом. Backup `89dc28c6-f69e-4977-a39a-acea173ef259.db` независимо прочитан **mode=ro**: SHA256 `fa0f07bbf750812292af3ff3491714602681dc8e4e208e8bce804d3b887a994c`, PRAGMA integrity_check=ok, partial progress в archive совпадает с report. Первоначально reviewer harness использовал неверное имя таблицы при read-only SELECT; исправлено на фактический `platform_objects`, затем проверка завершена. Archive не менялся.

## Changed-input protocol и browser evidence

Проверены фактические downloaded bytes/размеры/строки полного и обоих partial exports, SHA из accepted passport, все source part IDs в solution, пять свободных исходных кусков и три разных точных имени реестра у каждой карточки, 50 уникальных организаций. Полный export ready; deliberate failure и cancelled export остаются **partial**. Это изменённые открытые данные, не новый official closed exam.

Protocol observer=64,64с, original validator exit0, invalid/missing0 по сохранённому stdout. Здесь не запускался validator повторно и не пересчитывалась закрытая accuracy. Smoke all-NEW validator fixture явно подписана format-only, а synthetic economics/native PDF smoke не заменяет финальную экономику или реальные трудозамеры.

К моменту чтения завершились все шесть browser JSON: audit4 + real10 + integrated2 + post4 + design6 + next15 = **41 expected, 0 unexpected/flaky/skipped**. Сводка совпала с отдельными отчётами и общим runtime. Проверяющий их не перезапускал; это review записанных результатов. Дополнительно визуально просмотрены актуальные screenshots `production-consumed.png` и `partial-observation-inspected.png`: статусы/журнал и пояснение отзыва наблюдения читаемы; synthetic operator notes видны. Две картинки не означают ручную проверку всех экранов/состояний.

## Честные границы

Actual frozen TCP/browser runtime не является человеческим изготовлением стекла: physical_fabrication=not_run_synthetic_operator_acknowledgements, sensor_verified=false. Forced process termination не является power loss; power_loss=not_run. Clean-machine, человеческие пары труда и live AI не приняты. Финальные 600-секундный run/конкурсные CSV/PDF ещё не входят в это ревью.

Независимый пересчёт `NATIVE_ARTIFACT_REVIEW_92beb00_R2.json`: **0 ошибок**. Старый JSON v1 отдельно сохраняет временную оговорку первого child snapshot. Следующий шаг — RESUME и проверка финального accepted manifest/CSV/PDF/поставки.
