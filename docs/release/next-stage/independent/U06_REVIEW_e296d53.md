# Два дополнительных подтверждённых дефекта U06

Проверенный app SHA `e296d53c618f89d8a5699eb20d76018755bbd352`. По отдельному поручению интегратора оба подозрения воспроизведены через настоящий импорт, canonical C2/C3/platform, временную SQLite и HTTP. App-код не менялся. Два независимых regression cases FAIL на этом SHA; это дополнение к предыдущим R1–R3.

## U06-R1 — форма изменилась, площадь/стоимость совпали, причина не требуется

Заказ 40×30 мм, actual part 60×20 мм. Обе площади 1 200 мм², но это разные формы, не поворот. Материал/premium сохранены. Фактический прямоугольник помещается в реальный зарезервированный NX-R73.

`POST /cutting/executions` → 200. `POST /material-use/preview` показывает planned=actual=1200, planned value=actual value=5.40 ₸ (оценка material.csv, не цена продажи). `POST /material-use` с **пустым discrepancy_reason** → **200**, receipt reservation_state=consumed, заказ завершён, причина в ledger пустая.

Guard в platform/material_use.confirm сравнивает только площадь/стоимость. Обещание в record_execution о необходимости причины изменения фактических размеров не обеспечено для равной площади. Нужна проверка состава/геометрии, понятное отличие план/факт и явное основание даже при одинаковой сумме. Можно отвергнуть необъяснённое изменение при записи execution либо при финальном подтверждении; регрессия допускает оба безопасных места проверки.

Тест: `test_equal_area_wrong_shape_requires_explicit_discrepancy_reason`.

## U06-R2 — фактически нетронутый второй кусок списывается автоматически

Настоящая рабочая копия: NX-R73 и NX-R74 по 180×120 мм. Корзина из двух деталей 150×90 мм физически требует два куска; настоящий durable joint selection, bind, confirm, reserve, warehouse-check и handover это подтверждают. Reservation scope содержит оба куска.

Оператор записывает actual parts по 70×40 мм, оба размещены только на NX-R73. Все исходные part ID/material/premium сохранены. В discrepancy_reason явно сказано: «Actual parts are smaller; second reserved piece remained untouched».

`POST /cutting/executions` → 200. `POST /material-use` → **200**. В receipt post_remnant_versions присутствуют NX-R73 и NX-R74. **NX-R74.status=consumed**, хотя ни одна actual placement его не использует. Planned area=27 000 мм², actual area=5 600 мм²; valuation 121.50/25.20 ₸. Эти числа — площадь деталей/оценка материала, не площадь двух исходных листов и не выручка.

Причина: MaterialSource.confirm итерируется по всем reservations, не по фактически использованным родителям. Physical snapshot допускает дополнительный зарезервированный, но не использованный кусок. Нужно отвергнуть несогласованный actual parent scope до расхода либо явно и атомарно оформить нетронутые куски отдельно. Автоматически списывать их нельзя. Регрессия допускает безопасный отказ при записи execution или подтверждении, либо корректный успех без потребления нетронутого куска.

Тест: `test_basket_actual_uses_one_of_two_reserved_pieces_never_consumes_untouched_piece`.

## Проверки и ограничения

```powershell
$env:PYTHONPATH="$PWD/backend"
Genezis/.venv/Scripts/python.exe -m pytest tests/next_acceptance/test_independent_material_use_risks.py -q --tb=short
```

Первый run подтвердил R1; второй case первоначально остановился из-за неверного ожидания examiner harness (basket selection отвечает 200, не 202). После исправления harness R2 полностью выполнен и подтвердил списание второго куска. Критерии продукта не ослаблялись; ранний корректный отказ считается безопасным вариантом исправления.

Ни browser/EXE/live AI, ни человеческое физическое изготовление этим HTTP тестом не заявляются. Дефекты сразу переданы интегратору. Следующий шаг — исправление и независимый повтор; тяжёлые оптимизационные прогоны не выполнялись.
