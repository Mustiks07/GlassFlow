import {expect, test, type Page} from '@playwright/test';
import path from 'node:path';

async function setup(page: Page, name: string) {
  await page.goto('/'); await page.request.get('/api/v1/session');
  const source = await post(page, '/datasets/demo');
  const copy = await post(page, `/datasets/${source.dataset_id}/working-copy`, {name});
  await page.reload(); await page.locator('#dataset-select').selectOption(copy.dataset_id);
  return copy;
}
async function post(page: Page, route: string, data?: unknown) {
  const response = await page.request.post('/api/v1' + route, {data, headers: {'Idempotency-Key': `next-ui:${Date.now()}:${Math.random()}`}});
  expect(response.ok(), await response.text()).toBeTruthy(); return response.json();
}
async function job(page: Page, value: {job_id: string}) {
  let result: Record<string, any> = {};
  await expect.poll(async () => {result = await (await page.request.get(`/api/v1/jobs/${value.job_id}`)).json(); return result.state;}, {timeout: 55_000}).toBe('completed');
  return result.result;
}

test('real F0 UI: oversize rejection, unverified draft, changed-ID repeat and reserve bypass blocked', async ({page}) => {
  const workspace = await setup(page, 'Новые фактические выходы'); const dataset_id = workspace.dataset_id;
  const parent = await post(page, '/remnants', {dataset_id, remnant_id: 'UI-PARENT', material_id: 'clear-4', dimensions: {length_mm: 600, width_mm: 400}, defect: false, location_raw: 'Тестовый стеллаж', age_days: null});
  const reserved = await post(page, '/remnants/UI-PARENT/reserve', {dataset_id, expected_version: parent.version, owner_context: 'next-ui-operator', material_id: 'clear-4', dimensions: {length_mm: 100, width_mm: 100}});
  await post(page, '/remnants/UI-PARENT/consume', {dataset_id, expected_version: reserved.remnant.version, reservation_id: reserved.reservation.reservation_id});
  const impossible = await page.request.post('/api/v1/remnants/UI-PARENT/children', {headers: {'Idempotency-Key': 'new-http-bypass'}, data: {dataset_id, expected_version: 2, children: ['copy-a', 'copy-b'].map(remnant_id => ({remnant_id, dimensions: {length_mm: 600, width_mm: 400}, location_raw: 'Тест'}))}});
  expect(impossible.status()).toBe(422);
  await page.getByRole('link', {name: 'Остатки и раскрой', exact: true}).click();
  await page.getByText('Зарегистрировать или проверить дочерние остатки', {exact: true}).click();
  await page.getByLabel('Исходный списанный кусок').selectOption('UI-PARENT');
  await page.getByLabel('Выход 1: длина', {exact: true}).fill('700'); await page.getByLabel('Выход 1: ширина', {exact: true}).fill('400'); await page.getByLabel('Выход 1: место', {exact: true}).fill('Тестовая ячейка');
  await page.getByRole('button', {name: 'Сохранить черновик — не на складе', exact: true}).click();
  await expect(page.getByRole('paragraph').filter({hasText: 'Детали и дочерние остатки превышают площадь родителя.'})).toBeVisible();
  await page.getByLabel('Выход 1: длина', {exact: true}).fill('100'); await page.getByLabel('Выход 1: ширина', {exact: true}).fill('80');
  await expect(page.getByRole('button', {name: 'Подтвердить выходы и поставить на склад', exact: true})).toBeDisabled();
  const recorded = page.waitForResponse(response => response.url().endsWith('/remnants/UI-PARENT/children') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Сохранить черновик — не на складе', exact: true}).click();
  const body = await (await recorded).json(); expect(body.children).toHaveLength(1); expect(body.children[0].status).toBe('withdrawn');
  await expect(page.getByText('Требует проверки', {exact: true})).toBeVisible();
  const repeat = await page.request.post('/api/v1/remnants/UI-PARENT/children', {headers: {'Idempotency-Key': 'different-new-key'}, data: {dataset_id, expected_version: body.remnant.version, children: [{remnant_id: 'brand-new-copy', dimensions: {length_mm: 100, width_mm: 80}, location_raw: 'Другая ячейка'}]}});
  expect(repeat.status()).toBe(409);
  const child = body.children[0];
  const reserve = await page.request.post(`/api/v1/remnants/${child.remnant_id}/reserve`, {data: {dataset_id, expected_version: child.version, owner_context: 'other-operator', material_id: 'clear-4', dimensions: {length_mm: 20, width_mm: 20}}});
  expect(reserve.status()).toBe(409);
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/physical-draft.png')});
});

test('real projection UI: actual comparable plans, unknown labor, explicit assumptions and PDF', async ({page}) => {
  const workspace = await setup(page, 'Сценарная экономика'); const dataset_id = workspace.dataset_id;
  const plan = await job(page, await post(page, '/cutting/solve', {dataset_id, config: {profile: 'quick', time_limit_seconds: 2, workers: 1}}));
  const placed = plan.placements.find((placement: {remnant_id: string}) => placement.remnant_id !== 'NEW');
  const draft = await post(page, `/plans/${plan.plan_id}/draft`, {dataset_id, base_revision: plan.revision, edits: [{part_id: placed.part_id, action: 'unplace'}]});
  const validation = await page.request.post(`/api/v1/plans/${plan.plan_id}/validate?dataset_id=${dataset_id}&revision=${draft.plan.revision}`);
  expect(validation.ok()).toBeTruthy(); expect((await validation.json()).valid).toBe(true);
  await page.getByRole('link', {name: 'Экономика', exact: true}).click(); await page.getByRole('tab', {name: 'Сценарий с допущениями', exact: true}).click();
  const sources = await (await page.request.get(`/api/v1/economics/scenarios/sources?dataset_id=${dataset_id}`)).json();
  const ordered = [...sources.results].sort((a, b) => Number(a.material_value_tg) - Number(b.material_value_tg));
  await page.getByLabel('Результат для сравнения', {exact: true}).selectOption(ordered[0].reference);
  await page.getByLabel('Итоговый результат', {exact: true}).selectOption(ordered.at(-1).reference);
  for (const [label, value] of [['Операций в месяц', '100'], ['Наборов заказов в месяц', '1'], ['Стоимость часа, ₸', '3600'], ['Доля использования прироста, от 0 до 1', '1'], ['ИИ в месяц, ₸', '0'], ['Хостинг в месяц, ₸', '0'], ['Поддержка в месяц, ₸', '100'], ['Разовое внедрение, ₸', '1000']]) await page.getByLabel(label, {exact: true}).fill(value);
  for (const label of ['Основание стоимости часа', 'Источник месячного объёма', 'Основание расходов на ИИ, хостинг и поддержку', 'Основание стоимости внедрения', 'Основание доли использования материала']) await page.getByLabel(label, {exact: true}).fill('Явное синтетическое допущение UI-проверки, не измерение человека');
  await page.getByText('Диапазоны чувствительности допущений', {exact: true}).click();
  await page.getByLabel('Наборов заказов в месяц: минимум', {exact: true}).fill('0.5');
  await expect(page.getByRole('button', {name: 'Рассчитать с допущениями', exact: true})).toBeDisabled();
  await page.getByLabel('Наборов заказов в месяц: максимум', {exact: true}).fill('2');
  const created = page.waitForResponse(response => response.url().endsWith('/economics/projections') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Рассчитать с допущениями', exact: true}).click();
  const result = await (await created).json(); expect(result.results.labor_status).toBe('not_included'); expect(result.results.labor_capacity_value_tg).toBeNull(); expect(result.measured_release_eligible).toBe(false);
  await expect(page.getByText('Не включено: время неизвестно', {exact: true})).toBeVisible();
  const download = page.waitForEvent('download'); await page.getByRole('link', {name: 'Скачать сценарный PDF', exact: true}).click();
  await (await download).saveAs(path.resolve(__dirname, '../.results/next-stage/economics-scenario.pdf'));
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/projection.png')});
  await page.getByLabel('Предполагаемая разница времени на операцию, секунд').fill('-10');
  await expect(page.getByRole('button', {name: 'Рассчитать с допущениями', exact: true})).toBeDisabled();
  await page.getByLabel('Основание предположения о времени').fill('Синтетический сценарий замедления, не человеческий замер');
  const negative = page.waitForResponse(response => response.url().endsWith('/economics/projections') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Рассчитать с допущениями', exact: true}).click();
  const second = await (await negative).json(); expect(second.results.labor_status).toBe('assumption'); expect(Number(second.results.labor_capacity_value_tg)).toBeLessThan(0);
  await page.reload(); await page.getByRole('tab', {name: 'Сценарий с допущениями', exact: true}).click();
  await expect(page.getByLabel('Сохранённые расчёты с допущениями').locator('option')).toHaveCount(3);
  await page.getByRole('tab', {name: 'По настоящим трудозамерам', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Рассчитать сценарий', exact: true})).toBeDisabled();
});

test('real NEW UI: unknown catalog, explicit format, independent sheet inspection and one receipt', async ({page}) => {
  const workspace = await setup(page, 'Форматы и фактическое поступление'); const dataset_id = workspace.dataset_id;
  const plan = await job(page, await post(page, '/cutting/solve', {dataset_id, config: {profile: 'quick', time_limit_seconds: 2, workers: 1}}));
  await page.getByRole('link', {name: 'Остатки и раскрой', exact: true}).click();
  await page.getByText(/Требуется новый материал и геометрический запас/).click();
  const missing = page.waitForResponse(response => response.url().endsWith('/procurement/plans') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Рассчитать потребность в новых листах', exact: true}).click();
  expect((await (await missing).json()).status).toBe('needs_data');
  await expect(page.getByText(/Неизвестна — не заменяется нулём/)).toBeVisible();
  const need = await (await page.request.get(`/api/v1/plans/${plan.plan_id}/new-requirements?dataset_id=${dataset_id}&revision=${plan.revision}`)).json();
  const snapshot = await post(page, '/cutting/solve-input', {dataset_id});
  const material = need.rows.find((row: {material_id: string}) => !snapshot.materials.find((material: {material_id: string; tempered: boolean}) => material.material_id === row.material_id)?.tempered).material_id;
  await page.getByText('Подтверждённые форматы и цены листов', {exact: true}).click();
  await page.getByRole('button', {name: 'Добавить подтверждённый формат', exact: true}).click();
  for (const [label, value] of [['Формат 1: название', 'Синтетический UI-формат'], ['Формат 1: длина', '3000'], ['Формат 1: ширина', '2000'], ['Формат 1: источник формата', 'Синтетические подтверждённые факты для browser-проверки, не каталог KSM']]) await page.getByLabel(label, {exact: true}).fill(value);
  await page.getByLabel('Формат 1: материал', {exact: true}).selectOption(material);
  await page.getByLabel('Ответственный за справочник', {exact: true}).fill('Тестовый оператор');
  await page.getByLabel('Я проверил форматы и отдельные основания цен', {exact: true}).check();
  await page.getByRole('button', {name: 'Сохранить подтверждённые форматы', exact: true}).click();
  await expect(page.getByLabel('Я проверил форматы и отдельные основания цен', {exact: true})).not.toBeChecked();
  const proposed = page.waitForResponse(response => response.url().endsWith('/procurement/plans') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Рассчитать потребность в новых листах', exact: true}).click();
  const proposal = await (await proposed).json(); expect(proposal.sheets.length).toBeGreaterThan(0); expect(proposal.total_sheet_price_tg).toBeNull(); expect(proposal.official_coverage_delta).toBe(0); expect(proposal.supplier_order_sent).toBe(false);
  const before = await (await page.request.get(`/api/v1/datasets/${dataset_id}/remnants`)).json();
  await page.getByLabel('Поступил лист 1', {exact: true}).check();
  await page.getByText('Подтвердить фактическое поступление выбранных листов', {exact: true}).click();
  await expect(page.getByRole('button', {name: 'Учесть фактически поступившие листы', exact: true})).toBeDisabled();
  await page.getByLabel('Осмотр 1: длина', {exact: true}).fill('2999');
  await page.getByLabel('Осмотр 1: дефекты', {exact: true}).selectOption('1');
  await page.getByLabel('Номер документа поступления', {exact: true}).fill('UI-SYNTHETIC-RECEIPT');
  await page.getByLabel('Место поступивших листов', {exact: true}).fill('Тестовая зона приёмки');
  await page.getByLabel('Результат приёмки', {exact: true}).fill('Синтетическая browser-проверка: фактический лист короче, дефект явно отмечен');
  await page.getByLabel('Я проверил поступление, материал, фактические размеры и дефекты каждого выбранного листа', {exact: true}).check();
  const receipt = page.waitForResponse(response => response.url().includes('/procurement/plans/') && response.url().endsWith('/receive') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Учесть фактически поступившие листы', exact: true}).click();
  const response = await receipt; expect(response.ok(), await response.text()).toBeTruthy(); const value = await response.json();
  expect(value.remnants).toHaveLength(1); expect(value.remnants[0].dimensions.length_mm).toBe(2999); expect(value.remnants[0].defect).toBe(true); expect(value.remnants[0].original).toBe(false);
  await expect(page.getByText('Поступление записано один раз. Новые листы видны в рабочем складе.', {exact: true})).toBeVisible();
  await expect(page.getByRole('alert').filter({hasText: 'для его использования нужен новый раскрой.'})).toBeVisible();
  const after = await (await page.request.get(`/api/v1/datasets/${dataset_id}/remnants`)).json(); expect(after.total).toBe(before.total + 1);
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/new-receipt.png')});
});

test('real buyers UI: import actual v2 and v3, select the latest after reload, choose history explicitly', async ({page}) => {
  await setup(page, 'Версии реестра покупателей');
  await page.getByRole('link', {name: 'Продажа остатков', exact: true}).click();
  await page.getByText('Загрузить реестр и подтверждающие источники', {exact: true}).click();
  const versions: string[] = [];
  for (const version of ['v2', 'v3']) {
    await page.getByLabel('CSV реестра', {exact: true}).setInputFiles(path.resolve(__dirname, `../../../data/buyers/buyers.independent-${version}.csv`));
    await page.getByLabel('Основания и источники (JSON)', {exact: true}).setInputFiles(path.resolve(__dirname, `../../../data/buyers/evidence.independent-${version}.json`));
    const imported = page.waitForResponse(response => response.url().includes('/buyers/import') && response.request().method() === 'POST');
    await page.getByRole('button', {name: 'Проверить и импортировать', exact: true}).click();
    const result = await (await imported).json(); expect(result.status).toBe('verified'); versions.push(result.version);
    await expect(page.getByLabel('Версия реестра покупателей', {exact: true})).toHaveValue(result.version);
  }
  await page.reload();
  await expect(page.getByLabel('Версия реестра покупателей', {exact: true})).toHaveValue(versions[1]);
  await page.getByLabel('Поиск', {exact: true}).fill('INGLASS');
  await expect(page.getByRole('link', {name: 'INGLASS — Glass Industry', exact: true})).toBeVisible();
  await page.getByLabel('Версия реестра покупателей', {exact: true}).selectOption(versions[0]);
  await expect(page.getByRole('link', {name: 'INGLASS — Glass Industry', exact: true})).toHaveCount(0);
});

test('real typed plan UI: one-line clarification preserves another quote and explicit steps reserve once', async ({page}) => {
  const workspace = await setup(page, 'Связанный типизированный план'); const dataset_id = workspace.dataset_id;
  await page.getByText('Открыть пошаговый план работы', {exact: true}).click();
  await page.getByLabel('План заявки: клиент', {exact: true}).fill('UI-клиент'); await page.getByLabel('План заявки: сотрудник', {exact: true}).fill('UI-менеджер');
  await page.getByLabel('Запрос для пошагового плана', {exact: true}).fill('Стекло 6 мм прозрачное 450×370 мм, 2 штуки, евро-кромка по всем сторонам\nНеизвестный товар, требуется выбор');
  await page.getByLabel('Цель работы', {exact: true}).selectOption('reserve');
  const created = page.waitForResponse(response => response.url().endsWith('/assistant/intent-plans') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Подготовить план заявки', exact: true}).click();
  let plan = await (await created).json(); expect(plan.lines).toHaveLength(2); expect(plan.lines[0].quote.total_tg).toBe('3976.00'); expect(plan.total_tg).toBeNull();
  const firstQuote = plan.lines[0].quote.quote_id;
  const inventory = await (await page.request.get(`/api/v1/remnants?dataset_id=${dataset_id}&limit=200`)).json(); expect(inventory.some((row: {status: string}) => row.status === 'reserved')).toBe(false);
  await page.getByText('Уточнить параметры позиции 2', {exact: true}).click();
  await page.getByLabel('Позиция 2: товар', {exact: true}).selectOption(plan.lines[0].request.catalog_product_id);
  for (const [label, value] of [['Позиция 2: длина', '450'], ['Позиция 2: ширина', '370'], ['Позиция 2: количество', '1']]) await page.getByLabel(label, {exact: true}).fill(value);
  await page.getByLabel('Позиция 2: обработка', {exact: true}).selectOption('euro_edge');
  const updated = page.waitForResponse(response => response.url().includes('/assistant/intent-plans/') && response.request().method() === 'PUT');
  await page.getByRole('button', {name: 'Сохранить уточнение позиции 2', exact: true}).click();
  plan = await (await updated).json(); expect(plan.lines[0].quote.quote_id).toBe(firstQuote); expect(plan.total_tg).toBe('5964.00');
  await page.getByLabel('План заявки: сотрудник', {exact: true}).fill('Другой менеджер');
  await expect(page.getByRole('button', {name: 'Перепроверить факты и план', exact: true})).toBeDisabled();
  await page.getByLabel('План заявки: сотрудник', {exact: true}).fill('UI-менеджер');
  for (let count = 0; count < 9 && plan.state !== 'completed'; count++) {
    const waiting = plan.steps.find((step: {status: string}) => step.status === 'waiting');
    if (waiting) {
      await job(page, {job_id: waiting.result.job_id});
      const preview = page.waitForResponse(response => response.url().endsWith('/preview') && response.request().method() === 'POST');
      await page.getByRole('button', {name: 'Проверить готовность задания и продолжить', exact: true}).click(); plan = await (await preview).json();
    }
    const ready = plan.steps.find((step: {status: string}) => step.status === 'ready'); expect(ready).toBeTruthy();
    await page.getByLabel('Я проверил результат и подтверждаю только выбранный следующий шаг', {exact: true}).check();
    const applied = page.waitForResponse(response => response.url().endsWith('/confirm') && response.request().method() === 'POST');
    await page.getByRole('button', {name: ready.label_ru, exact: true}).click(); plan = await (await applied).json();
  }
  expect(plan.state).toBe('completed'); expect(plan.steps.find((step: {operation: string}) => step.operation === 'reserve').status).toBe('completed');
  await expect(page.getByRole('link', {name: 'Открыть общую корзину в разделе «Заказы и склад»'})).toHaveAttribute('href', new RegExp(`basket_id=${plan.basket_id}`));
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/intent-reserved.png')});
});

test('real quality UI: certified area bound is distinct from found plan and exact evidence downloads', async ({page}) => {
  const workspace = await setup(page, 'Независимая граница площади'); const dataset_id = workspace.dataset_id;
  await job(page, await post(page, '/cutting/solve', {dataset_id, config: {profile: 'quick', time_limit_seconds: 2, workers: 1}}));
  await page.getByRole('link', {name: 'Остатки и раскрой', exact: true}).click();
  await page.getByText('Проверяемая граница качества раскроя', {exact: true}).click();
  await expect(page.getByText('Граница проверена независимым проверяющим', {exact: true})).toBeVisible();
  await expect(page.getByText('Оптимальность плана не доказана. Граница не является найденной раскладкой.', {exact: true})).toBeVisible();
  const downloaded = page.waitForEvent('download');
  await page.getByRole('link', {name: 'Скачать точный сертификат и отчёт', exact: true}).click();
  await (await downloaded).saveAs(path.resolve(__dirname, '../.results/next-stage/quality-certificate.json'));
  await page.setViewportSize({width: 1093, height: 614});
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/quality-bound-125pct.png')});
});

test('real stock UI: pieces and unverified children beyond row 200 remain searchable and selectable for inspection', async ({page}) => {
  const workspace = await setup(page, 'Пагинация настоящего склада'); const dataset_id = workspace.dataset_id;
  for (let start = 0; start < 200; start += 8) await Promise.all(Array.from({length: Math.min(8, 200 - start)}, (_, index) => post(page, '/remnants', {
    dataset_id, remnant_id: `A-ui-${String(start + index).padStart(3, '0')}`, material_id: 'clear-4', dimensions: {length_mm: 50, width_mm: 50}, defect: false, location_raw: 'Синтетическая проверка пагинации', age_days: null,
  })));
  const reserved = await post(page, '/remnants/R006/reserve', {dataset_id, expected_version: 0, owner_context: 'UI-осмотр', material_id: 'clear-6', dimensions: {length_mm: 100, width_mm: 80}});
  await post(page, '/remnants/R006/consume', {dataset_id, expected_version: reserved.remnant.version, reservation_id: reserved.reservation.reservation_id});
  await post(page, '/remnants/R006/children', {dataset_id, expected_version: 2, children: [{remnant_id: 'zz-last-child', dimensions: {length_mm: 100, width_mm: 80}, location_raw: 'Последняя тестовая ячейка'}]});
  await page.getByRole('link', {name: 'Остатки и раскрой', exact: true}).click();
  await page.getByLabel('Поиск', {exact: true}).fill('zz-last-child');
  const row = page.getByRole('row').filter({hasText: 'zz-last-child'}); await expect(row).toHaveCount(1); await expect(row).toContainText('Требует проверки');
  await page.getByText('Зарегистрировать или проверить дочерние остатки', {exact: true}).click();
  await page.getByLabel('Исходный списанный кусок').selectOption('R006');
  await expect(page.getByText('Кусок zz-last-child', {exact: true})).toBeVisible();
  await expect(page.getByRole('button', {name: 'Проверить весь набор и поставить на склад', exact: true})).toBeDisabled();
});
