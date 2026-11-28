# Экономика: источник чисел и условия выпуска

`economics.pdf` еще не выпущен: нет десяти фактических пар ручного/прикладного активного времени и выбранных командой расходов.
Проверенные сопоставимые baseline/final на одних входах уже [получены](../release/audit/README.md).
Пользовательский путь: Рабочее место → Экономика → выбрать реальные результаты и протокол → допущения → расчёт/PDF; JSON и ввод ID не требуются.
Исследовательские 1 017 742,15 / 117 888,85 не являются константами генератора.

Реализация: `backend/glassflow/modules/platform/reports.py`, `scripts/build_reports.py`.
Генератор требует actual ready RunManifest, минимум 10 разных labor_studies с protocol/observer/measured_at,
определенными началом/концом и measured manual_active_seconds/app_active_seconds. Положительная задержка
ответа CRM не используется как труд. Синтетические данные запрещены для final reports.

Формулы economics-v2: Δ материала = (итог - baseline) × monthly_dataset_multiplier × material_use_fraction;
труд = median(manual_seconds - app_seconds) / 3600 × monthly_operations × hourly_rate_tg;
чистый сценарный эффект = Δ материала + труд - AI - hosting - support;
окупаемость = implementation / эффект только при эффекте > 0.
Это сценарная оценка, а не выручка, прибыль или измеренный uplift CRM. Карточки не считаются продажами.

В evidence JSON раздел `economics` содержит decimal strings:
final_material_value_tg, baseline_material_value_tg, monthly_dataset_multiplier, monthly_operations,
hourly_rate_tg, ai_monthly_tg, hosting_monthly_tg, support_monthly_tg, implementation_tg.
Обязательны baseline_validation_ref/final_validation_ref, baseline_description, hourly_rate_basis,
monthly_volume_basis, implementation_basis и ai_cost_basis. Любая неподтвержденная стоимость подписывается
сценарным допущением; бесплатная квота не объявляется подтвержденной без реального теста C3.

AI basis включает фактические input/output/reasoning токены, retries/verifier, тариф и дату/курс/источник;
хостинг отдельно. Ставка часа - источник либо явное допущение команды.

После получения evidence:

```powershell
uv run python scripts/build_reports.py --evidence actual-report-evidence.json --output output/reports --font C:/Windows/Fonts/arial.ttf
```

PDF должен занимать ровно одну страницу. Финальные файлы отрендерить Poppler, открыть все страницы,
сверить числа с тем же run и только затем указать visual_review=passed в report-build.json.
Макет проверен синтетическим preview, который не является economics.pdf для жюри.

## Отдельная сценарная оценка следующего этапа

В разделе «Экономика» можно выбрать два реальных сравнимых результата раскроя,
внести подписанные допущения и скачать одностраничный сценарный PDF без JSON и консоли.
Это отдельный `/economics/projections`, не фиктивное заполнение десяти LaborStudy-пар.
Время можно не включать: тогда labor_capacity_value_tg=null, труд/ставка/число операций
не используются и не показываются как измеренные нули. При явном допущении времени
нужно его основание; отрицательное значение и отсутствие окупаемости допустимы.

Шаблон условных параметров — `NEXT_STAGE_SCENARIO_ASSUMPTIONS.json`. Он описывает
бюджетный пример, а не расходы KSM. Сравнение quick/extended является сравнением
двух автоматизированных режимов; оно не доказывает экономию против ручной работы.
Реальные refs и значения планов подставляются после принятого run, пределы чувствительности
и неизвестные статьи сохраняются. Чтобы получить измеренную экономику, нужен прежний
мастер с настоящим протоколом десяти пар. Обе модели используют общую арифметику;
различия оснований и допуска явно отражены в PDF и release evidence.

## U07: сценарий для интерфейса и PDF

Контракт: `docs/architecture/UPGRADE_CONTRACTS_v1_1.md`, Python DTO `contracts/economics.py`.
Чистая формула перенесена в `modules/platform/economics.py`; HTTP и PDF используют ее напрямую.
POST `/api/v1/economics/scenarios`, PUT `/{id}` с expected_version и Idempotency-Key;
GET `/{id}?dataset_id=&version=` и `/{id}/pdf?dataset_id=&version=` читают ту же историческую версию.
Для C1: показывать результаты backend, не пересчитывать их в JS. Hash inputs/result и formula_version совпадают.

У замера обязательны operator/observer, task_input_ref, оба result refs, timezone start/finish timestamps,
active seconds внутри elapsed time, число ошибок и rework seconds (уже включены в active time).
`measurement_status=supplied_measurements` означает данные пользователя, не независимую верификацию;
`synthetic` не допускается в финальную записку даже при подмене внешнего флага evidence.

`material_use_fraction` и basis — явное допущение доли использования прироста. Подтвержденное использование
value+ref, потенциальная продажа и фактическая выручка+ref — отдельные поля; они не суммируются с net.
Sensitivity: low/high объемов, ставки часа, доли; считаются углы диапазонов и min/max парной экономии.
Это диапазон сценариев, не доверительный интервал. При net<=0 окупаемость null, PDF пишет, что она не определена.

HTTP PDF помечен сценарным, competition_release_eligible=false; final builder по-прежнему требует ready same-run.
Положительный и отрицательный synthetic PDF скачаны через actual API, отрендерены Poppler и просмотрены:
одна страница, кириллица/значения/таблица/hash без обрезания. `.qa/u07-preview` не входит в конкурсный пакет.
