import {expect, test, type Page} from '@playwright/test';
import path from 'node:path';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';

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
async function handedOverOrder(page: Page, dataset_id: string) {
  const versions = await (await page.request.get(`/api/v1/catalog/versions?dataset_id=${dataset_id}`)).json();
  let quote = await post(page, '/quotes', {dataset_id, kb_version: versions.find((value: {current: boolean}) => value.current).kb_version, catalog_product_id: 'steklo-6-prozrachnoe', customer_id: 'UI-физический-заказ', dimensions: {length_mm: 200, width_mm: 100}, quantity: 1, processing: {kind: 'euro_edge', sides: 'all'}, inventory_mode: 'free_whole_remnants'});
  quote = await post(page, `/quotes/${quote.quote_id}/confirm`, {dataset_id, expected_revision: quote.revision, confirmed_by: 'UI-проверяющий'});
  const parent = await (await page.request.get(`/api/v1/remnants/${quote.candidate_refs[0].remnant_id}?dataset_id=${dataset_id}`)).json();
  let sheet = await post(page, '/order-sheets', {dataset_id, customer_ref: quote.customer_id, request_text: 'Синтетическая browser-проверка фактического производства'});
  for (const operation of ['bind', 'confirm', 'reserve', 'warehouse-check', 'handover']) sheet = await post(page, `/order-sheets/${sheet.order_id}/${operation}`, {dataset_id, expected_version: sheet.version, operator: 'UI-физический-оператор', note: 'Явная синтетическая проверка реального HTTP без датчиков', ...(operation === 'bind' ? {quote_id: quote.quote_id, quote_revision: quote.revision, remnant_id: parent.remnant_id, remnant_version: parent.version} : {})});
  return {sheet, parent};
}
async function productionProfile(page: Page) {
  for (const [label, value] of [['Производство: оборудование', 'Синтетический подтверждённый гильотинный профиль UI'], ['Производство: потери на рез', '0'], ['Производство: сотрудник', 'UI-производственный оператор'], ['Производство: основание', 'Синтетическая browser-проверка, нулевые потери заданы явно; не реальные замеры KSM']]) await page.getByLabel(label, {exact: true}).fill(value);
  await page.getByLabel('Я подтвердил оборудование, гильотинный режим и модель потерь', {exact: true}).check();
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
  await page.getByText('Помочь составить структуру задачи', {exact: true}).click();
  await expect(page.getByLabel('Попросить настроенную модель предложить структуру', {exact: true})).not.toBeChecked();
  const proposed = page.waitForResponse(response => response.url().endsWith('/assistant/intent-proposals') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Подготовить предложение шагов', exact: true}).click(); const proposal = await (await proposed).json(); expect(proposal.origin).toBe('deterministic'); expect(proposal.model_call_count).toBe(0);
  await page.getByRole('button', {name: 'Использовать структуру для предпросмотра', exact: true}).click();
  const created = page.waitForResponse(response => response.url().endsWith('/assistant/intent-plans') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Подготовить план заявки', exact: true}).click();
  let plan = await (await created).json(); expect(plan.proposal_ref).toBe(proposal.proposal_id); expect(plan.lines).toHaveLength(2); expect(plan.lines[0].quote.total_tg).toBe('3976.00'); expect(plan.total_tg).toBeNull();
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
  for (let count = 0; count < 13 && plan.state !== 'completed'; count++) {
    const waiting = plan.steps.find((step: {status: string}) => step.status === 'waiting');
    if (waiting) {
      await job(page, {job_id: waiting.result.job_id});
      const preview = page.waitForResponse(response => response.url().endsWith('/preview') && response.request().method() === 'POST');
      await page.getByRole('button', {name: 'Проверить готовность задания и продолжить', exact: true}).click(); plan = await (await preview).json();
    }
    const ready = plan.steps.find((step: {status: string}) => step.status === 'ready'); expect(ready).toBeTruthy();
    if (ready.operation === 'choose_variant') {await expect(page.getByRole('button', {name: ready.label_ru, exact: true})).toBeDisabled(); await page.getByRole('radio', {name: 'Выбрать: Максимум площади исходных остатков', exact: true}).check();}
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

test('real decision UI: full same-snapshot alternatives stay read-only until explicit reserve confirmation', async ({page}) => {
  const workspace = await setup(page, 'Полные варианты по целям'); const dataset_id = workspace.dataset_id;
  await job(page, await post(page, '/cutting/solve', {dataset_id, config: {profile: 'quick', time_limit_seconds: 2, workers: 1}}));
  await page.getByRole('link', {name: 'Остатки и раскрой', exact: true}).click();
  await page.getByText('Сравнить цели и выбрать рабочий вариант', {exact: true}).click();
  const panel = page.getByText('Сравнить цели и выбрать рабочий вариант', {exact: true}).locator('..');
  await panel.getByLabel('Бюджет поиска вариантов, секунд', {exact: true}).fill('3');
  const started = page.waitForResponse(response => response.url().endsWith('/cutting/scenarios/solve') && response.request().method() === 'POST');
  await panel.getByRole('button', {name: 'Рассчитать полные варианты', exact: true}).click(); const pending = await (await started).json();
  const output = await job(page, pending); const comparison = output.scenario; expect(comparison.alternatives).toHaveLength(3);
  await expect(panel.getByRole('table')).toBeVisible();
  const stock = await (await page.request.get(`/api/v1/remnants?dataset_id=${dataset_id}&limit=200`)).json(); expect(stock.some((row: {status: string}) => row.status === 'reserved')).toBe(false);
  await panel.getByRole('radio', {name: 'Выбрать: Максимум площади исходных остатков', exact: true}).check();
  await expect(panel.getByRole('button', {name: 'Применить выбранный вариант и зарезервировать', exact: true})).toBeDisabled();
  await panel.getByLabel('Я проверил полный вариант и подтверждаю его применение с резервом материалов', {exact: true}).check();
  const confirmed = page.waitForResponse(response => response.url().includes('/cutting/scenarios/') && response.url().endsWith('/confirm') && response.request().method() === 'POST');
  await panel.getByRole('button', {name: 'Применить выбранный вариант и зарезервировать', exact: true}).click();
  const response = await confirmed; expect(response.ok(), await response.text()).toBeTruthy(); expect((await response.json()).state).toBe('confirmed');
  await expect(panel.getByText('Выбранный вариант применён', {exact: true})).toBeVisible();
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/decision-variants.png')});
});

test('real recovery UI: measured interval, actual repair worker, explicit choice and restored history', async ({page}) => {
  const workspace = await setup(page, 'Восстановление после замера'); const dataset_id = workspace.dataset_id;
  const plan = await job(page, await post(page, '/cutting/solve', {dataset_id, config: {profile: 'quick', time_limit_seconds: 2, workers: 1}}));
  const piece = plan.placements.find((placement: {remnant_id: string}) => placement.remnant_id !== 'NEW').remnant_id;
  await page.getByRole('link', {name: 'Остатки и раскрой', exact: true}).click();
  await page.getByText('Зарегистрировать изменение и проверить связанные действия', {exact: true}).click();
  const panel = page.getByText('Зарегистрировать изменение и проверить связанные действия', {exact: true}).locator('..');
  await panel.getByLabel('Наблюдаемый кусок', {exact: true}).selectOption(piece);
  await panel.getByLabel('Новая фактическая длина', {exact: true}).fill('100'); await panel.getByLabel('Новая фактическая ширина', {exact: true}).fill('100');
  await panel.getByLabel('Указать подтверждённый диапазон замера', {exact: true}).check();
  for (const [label, value] of [['Минимальная длина', '90'], ['Минимальная ширина', '90'], ['Максимальная длина', '110'], ['Максимальная ширина', '110']]) await panel.getByLabel(label, {exact: true}).fill(value);
  await panel.getByLabel('Основание диапазона', {exact: true}).fill('Синтетическая операторская граница UI-теста, не вероятность брака');
  await panel.getByLabel('Сотрудник, подтвердивший наблюдение', {exact: true}).fill('UI-оператор');
  await panel.getByLabel('Основание наблюдения или решения', {exact: true}).fill('Синтетический новый замер в изолированной тестовой SQLite');
  await panel.getByLabel('Я проверил введённые сведения и подтверждаю выбранное действие', {exact: true}).check();
  const observed = page.waitForResponse(response => response.url().endsWith('/recovery/events') && response.request().method() === 'POST');
  await panel.getByRole('button', {name: 'Зафиксировать наблюдение и проверить связи', exact: true}).click(); const event = await (await observed).json(); expect(event.domain_change_applied).toBe(true);
  await panel.getByLabel('План для восстановления', {exact: true}).selectOption(plan.plan_id); await panel.getByLabel('Бюджет восстановления, секунд', {exact: true}).fill('3');
  await panel.getByLabel('Искать отдельно по нижней подтверждённой границе замера', {exact: true}).check();
  await panel.getByLabel('Я проверил введённые сведения и подтверждаю выбранное действие', {exact: true}).check();
  const repairing = page.waitForResponse(response => response.url().includes('/recovery/events/') && response.url().endsWith('/solve') && response.request().method() === 'POST');
  await panel.getByRole('button', {name: 'Рассчитать варианты восстановления', exact: true}).click(); const repair = await (await repairing).json(); expect(repair.repair_job_id).toBeTruthy(); await job(page, {job_id: repair.repair_job_id});
  await expect(panel.getByRole('table', {name: ''}).last()).toBeVisible();
  await panel.getByRole('radio', {name: 'Выбрать: Максимум площади исходных остатков', exact: true}).check();
  await panel.getByLabel('Я проверил полный вариант восстановления и подтверждаю его применение с резервом', {exact: true}).check();
  const accepted = page.waitForResponse(response => response.url().includes('/recovery/events/') && response.url().endsWith('/confirm') && response.request().method() === 'POST');
  await panel.getByRole('button', {name: 'Применить выбранное восстановление', exact: true}).click(); const final = await (await accepted).json(); expect(final.status).toBe('resolved');
  await page.reload(); await page.getByText('Зарегистрировать изменение и проверить связанные действия', {exact: true}).click();
  await page.getByLabel('Сохранённые изменения', {exact: true}).selectOption(event.event_id);
  await expect(page.getByText('Восстановление применено; выполненная история сохранена', {exact: true})).toBeVisible();
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/recovery-resumed.png')});
});

test('real complete run UI: pinned buyers, all five downloads and exact public facts without API IDs', async ({page, context}) => {
  test.setTimeout(150_000);
  await page.goto('/'); await page.request.get('/api/v1/session'); const source = await post(page, '/datasets/demo');
  const imported = await page.request.post(`/api/v1/buyers/import?dataset_id=${source.dataset_id}`, {multipart: {
    file: {name: 'buyers.csv', mimeType: 'text/csv', buffer: await readFile(path.resolve(__dirname, '../../../data/buyers/buyers.independent-v3.csv'))},
    evidence: {name: 'evidence.json', mimeType: 'application/json', buffer: await readFile(path.resolve(__dirname, '../../../data/buyers/evidence.independent-v3.json'))},
  }, headers: {'Idempotency-Key': `ui-full-buyers:${Date.now()}`}}); expect(imported.ok(), await imported.text()).toBeTruthy(); const registry = await imported.json();
  await page.reload(); await page.locator('#dataset-select').selectOption(source.dataset_id); await page.getByRole('link', {name: 'Прогоны и экспорт', exact: true}).click();
  await expect(page.getByLabel('Проверенный реестр покупателей прогона', {exact: true})).toHaveValue(registry.version);
  await page.getByLabel('Профиль раскроя прогона', {exact: true}).selectOption('quick');
  await page.getByLabel('Общий бюджет, секунд', {exact: true}).fill('60'); await page.getByLabel('Резерв на проверку и экспорт, секунд', {exact: true}).fill('10');
  await page.getByRole('button', {name: 'Запустить прогон', exact: true}).click();
  const started = page.waitForResponse(response => response.url().endsWith('/runs') && response.request().method() === 'POST');
  await page.getByRole('dialog').getByRole('button', {name: 'Запустить', exact: true}).click(); const response = await started; expect(response.ok(), await response.text()).toBeTruthy(); const created = await response.json();
  await expect(page.getByText('Сначала сохраните полный проверенный комплект.', {exact: true})).toBeVisible();
  await expect.poll(async () => (await (await page.request.get(`/api/v1/runs/${created.run_id}`)).json()).status, {timeout: 80_000}).toBe('completed');
  await expect(page.getByRole('button', {name: 'Проверить и подготовить файлы', exact: true})).toBeEnabled();
  await page.getByRole('button', {name: 'Проверить и подготовить файлы', exact: true}).click();
  const exported = page.waitForResponse(result => result.url().endsWith(`/runs/${created.run_id}/export`) && result.request().method() === 'POST');
  await page.getByRole('dialog').getByRole('button', {name: 'Проверить и подготовить', exact: true}).click(); const packet = await (await exported).json(); expect(packet.status).toBe('ready');
  const manifest = await (await page.request.get(packet.files['manifest.json'])).json(); expect(manifest.buyer_registry_version).toBe(registry.version);
  for (const name of ['solution.csv', 'sale_cards.csv', 'answers.csv', 'picks.csv', 'verdicts.csv']) {
    const downloaded = page.waitForEvent('download'); await page.locator('ul.downloads li').filter({hasText: name}).getByRole('link', {name: 'Скачать', exact: true}).click();
    const destination = path.resolve(__dirname, `../.results/next-stage/ui-full-run/${name}`); await (await downloaded).saveAs(destination);
    expect(createHash('sha256').update(await readFile(destination)).digest('hex')).toBe(manifest.files[name]);
  }
  const factsResponse = page.waitForResponse(result => result.url().endsWith(`/runs/${created.run_id}/public-facts`));
  await page.getByRole('button', {name: 'Получить проверенные числа для README', exact: true}).click(); const facts = await (await factsResponse).json(); expect(facts.run_id).toBe(created.run_id);
  await expect(page.getByText('Числа и смысл оценки проверены', {exact: true})).toBeVisible();
  await context.grantPermissions(['clipboard-read', 'clipboard-write']); await page.getByRole('button', {name: 'Скопировать проверенный блок для README', exact: true}).click();
  // Windows clipboard normalizes LF to CRLF; public_facts.check_summary applies the same normalization.
  await expect(page.getByText('Блок скопирован целиком, включая служебные метки проверки', {exact: true})).toBeVisible(); expect((await page.evaluate(() => navigator.clipboard.readText())).replace(/\r\n/g, '\n')).toBe(facts.readme_summary);
  const downloaded = page.waitForEvent('download'); await page.getByRole('link', {name: 'Скачать текст для README', exact: true}).click(); const destination = path.resolve(__dirname, '../.results/next-stage/README-verified-facts.txt'); await (await downloaded).saveAs(destination); expect(await readFile(destination, 'utf8')).toBe(facts.readme_summary);
  expect(facts.readme_summary).toContain('<!-- GLASSFLOW_ACCEPTED_FACTS_BEGIN -->'); expect(facts.readme_summary).toContain('<!-- GLASSFLOW_ACCEPTED_FACTS_END -->');
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/readme-facts.png')});
});

test('real production UI: portfolio program has explicit profile and independent replay without physical confirmation', async ({page}) => {
  const workspace = await setup(page, 'Производственная программа портфеля'); const dataset_id = workspace.dataset_id;
  await job(page, await post(page, '/cutting/solve', {dataset_id, config: {profile: 'quick', time_limit_seconds: 2, workers: 1}}));
  await page.getByRole('link', {name: 'Остатки и раскрой', exact: true}).click();
  await page.getByText('Производственная последовательность выбранного плана', {exact: true}).click();
  await expect(page.getByRole('button', {name: 'Построить и независимо проверить программу', exact: true})).toBeDisabled();
  await expect(page.getByLabel('Производство: потери на рез', {exact: true})).toHaveValue('');
  await productionProfile(page);
  const built = page.waitForResponse(response => response.url().endsWith('/cut-program') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Построить и независимо проверить программу', exact: true}).click(); const response = await built; expect(response.ok(), await response.text()).toBeTruthy(); const value = await response.json();
  expect(value.physical_execution_confirmed).toBe(false); expect(value.program.profile.kerf_mm).toBe(0);
  await expect(page.getByText('Программа не подтверждает физическое выполнение.', {exact: false})).toBeVisible();
  expect(value.program.status === 'certified_sequence' ? value.replay.sequence_verified : value.program.reasons_ru.length > 0).toBeTruthy();
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/production-plan.png')});
});

test('real production UI: partial cuts survive reload, resume by history and atomic outputs follow final confirmation', async ({page}) => {
  const workspace = await setup(page, 'Фактические резы и возобновление'); const dataset_id = workspace.dataset_id;
  const {sheet, parent} = await handedOverOrder(page, dataset_id);
  await page.goto(`/#/orders?order_id=${sheet.order_id}`);
  await page.getByRole('button', {name: 'Проверить фактическое исполнение', exact: true}).click();
  const parallelBody = {dataset_id, subject_type: 'order', subject_id: sheet.order_id, expected_version: sheet.version, execution_ref: 'new', execution_version: 1, operator: 'UI-не начатый черновик', note: 'Синтетическая проверка readonly альтернативной истории при частичных операциях'};
  const parallelTemplate = await post(page, '/cutting/execution-template', parallelBody); const parallel = await post(page, '/cutting/executions', {...parallelBody, parts: parallelTemplate.parts, placements: parallelTemplate.placements});
  await page.getByLabel('Проверить производственную программу и учитывать выходы исполнения', {exact: true}).check();
  await productionProfile(page);
  const built = page.waitForResponse(response => response.url().endsWith('/cutting/cut-program') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Построить программы фактического исполнения', exact: true}).click(); const evidence = await (await built).json(); expect(evidence.replay.sequence_verified).toBe(true); expect(evidence.program.operations.length).toBeGreaterThan(1);
  const offcuts = Object.entries(evidence.replay.offcuts) as [string, {length_mm: number; width_mm: number}][];
  const outputIndex = offcuts.findIndex(([, rectangle]) => Math.min(rectangle.length_mm, rectangle.width_mm) > 15) + 1; expect(outputIndex).toBeGreaterThan(0);
  await page.getByLabel(`Сохранить выход ${parent.remnant_id} ${outputIndex}`, {exact: true}).check();
  await page.getByLabel(`Место выхода ${parent.remnant_id} ${outputIndex}`, {exact: true}).fill('Синтетическая проверенная ячейка выхода UI');
  await page.getByLabel('Я проверил программы, выбранные выходы и места хранения', {exact: true}).check();
  const attached = page.waitForResponse(response => /\/cutting\/executions\/[^/]+\/production$/.test(response.url()) && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Закрепить программы и выходы исполнения', exact: true}).click(); const execution = await (await attached).json();
  await page.getByLabel(`Выполнено операций куска ${parent.remnant_id}`, {exact: true}).fill('1');
  await page.getByLabel('Я сверил фактически выполненные операции, это не данные датчика', {exact: true}).check();
  await page.getByRole('button', {name: 'Записать фактически выполненные операции', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Проверить фактическое исполнение', exact: true})).toBeDisabled();
  await expect(page.getByRole('button', {name: 'Подтвердить фактический расход один раз', exact: true})).toBeDisabled();
  const before = await (await page.request.get(`/api/v1/remnants/${parent.remnant_id}?dataset_id=${dataset_id}`)).json(); expect(before.status).toBe('reserved');
  await page.getByText('Исправить складские метки выходов', {exact: true}).click(); await page.getByLabel('Складская метка выхода 1', {exact: true}).fill(parent.remnant_id);
  await page.getByLabel('Метки выходов: сотрудник', {exact: true}).fill('UI-оператор меток'); await page.getByLabel('Метки выходов: причина', {exact: true}).fill('Синтетическая проверка конфликта метки после частичных операций'); await page.getByLabel('Я проверил метки; размеры, места и выполненные операции не меняются', {exact: true}).check();
  const conflict = page.waitForResponse(response => response.url().endsWith('/output-identities') && response.request().method() === 'POST'); await page.getByRole('button', {name: 'Сохранить исправленные метки выходов', exact: true}).click(); expect((await conflict).status()).toBe(409);
  await page.getByLabel('Складская метка выхода 1', {exact: true}).fill(''); await page.getByLabel('Я проверил метки; размеры, места и выполненные операции не меняются', {exact: true}).check(); await page.getByRole('button', {name: 'Сохранить исправленные метки выходов', exact: true}).click(); await expect(page.getByText('Свободные метки сохранены. Физические операции и геометрия не изменены.', {exact: true})).toBeVisible();
  await page.reload(); await page.getByText('Сохранённые исполнения и фактические операции', {exact: true}).click();
  await expect(page.getByLabel('Выбрать сохранённое исполнение', {exact: true})).toHaveValue(execution.execution_ref);
  await page.getByLabel('Выбрать сохранённое исполнение', {exact: true}).selectOption(parallel.execution_ref); await page.getByRole('button', {name: 'Открыть или продолжить сохранённое исполнение', exact: true}).click();
  await expect(page.getByText('Эта запись открыта только для просмотра:', {exact: false})).toBeVisible(); await expect(page.getByLabel(`Выполнено операций куска ${parent.remnant_id}`, {exact: true})).toHaveCount(0);
  await page.getByLabel('Выбрать сохранённое исполнение', {exact: true}).selectOption(execution.execution_ref);
  await page.getByRole('button', {name: 'Открыть или продолжить сохранённое исполнение', exact: true}).click();
  await expect(page.getByLabel(`Выполнено операций куска ${parent.remnant_id}`, {exact: true})).toHaveValue('1');
  await expect(page.getByLabel('Фактическая длина, мм', {exact: true})).toBeDisabled();
  await page.getByLabel(`Выполнено операций куска ${parent.remnant_id}`, {exact: true}).fill(String(evidence.program.operations.length));
  await page.getByLabel('Операции: сотрудник', {exact: true}).fill('UI-производственный оператор'); await page.getByLabel('Операции: результат проверки', {exact: true}).fill('Синтетическое подтверждение всех операций UI, не датчик');
  await page.getByLabel('Я сверил фактически выполненные операции, это не данные датчика', {exact: true}).check();
  await page.getByRole('button', {name: 'Записать фактически выполненные операции', exact: true}).click();
  await expect(page.getByText('Все операции программы отмечены выполненными', {exact: true})).toBeVisible();
  await page.getByLabel('Результат проверки / причина расхождения', {exact: true}).fill('Синтетическое фактическое исполнение и выход сверены в browser-тесте');
  await page.getByRole('button', {name: 'Проверить последствия фактического расхода', exact: true}).click();
  await expect(page.getByText('Фактическая геометрия проверена.', {exact: false})).toBeVisible();
  await page.getByLabel('Я сверил фактические детали и подтверждаю расход материала', {exact: true}).check();
  const consumed = page.waitForResponse(response => response.url().endsWith('/material-use') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Подтвердить фактический расход один раз', exact: true}).click(); const result = await consumed; expect(result.ok(), await result.text()).toBeTruthy(); const usage = await result.json();
  expect(usage.receipt.assessment.execution_ref).toBe(execution.execution_ref);
  await expect(page.getByText('Фактический расход записан. Повторного списания нет.', {exact: true})).toBeVisible();
  const stock = await (await page.request.get(`/api/v1/remnants?dataset_id=${dataset_id}&limit=200`)).json(); const children = stock.filter((piece: {location_raw: string}) => piece.location_raw === 'Синтетическая проверенная ячейка выхода UI'); expect(children).toHaveLength(1); expect(children[0].status).toBe('available');
  const summary = await (await page.request.get(`/api/v1/material-use/summary?dataset_id=${dataset_id}`)).json(); expect(summary.confirmation_count).toBe(1);
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/production-consumed.png')});
});

test('real actual-use UI: changed shapes need review and an untouched reserved piece returns only after explicit inspection', async ({page}) => {
  const workspace = await setup(page, 'Фактическая геометрия и явный возврат'); const dataset_id = workspace.dataset_id;
  const stock = await (await page.request.get(`/api/v1/remnants?dataset_id=${dataset_id}&limit=200`)).json();
  for (const piece of stock.filter((piece: {material_id: string}) => piece.material_id === 'clear-6')) await post(page, `/remnants/${piece.remnant_id}/withdraw`, {dataset_id, expected_version: piece.version, reason: 'Изолированный синтетический склад browser-теста'});
  for (const remnant_id of ['UI-RETURN-A', 'UI-RETURN-B']) await post(page, '/remnants', {dataset_id, remnant_id, material_id: 'clear-6', dimensions: {length_mm: 180, width_mm: 120}, defect: false, location_raw: `Явно осматриваемый тестовый стеллаж ${remnant_id}`, age_days: null});
  const versions = await (await page.request.get(`/api/v1/catalog/versions?dataset_id=${dataset_id}`)).json();
  const request = {dataset_id, kb_version: versions.find((version: {current: boolean}) => version.current).kb_version, catalog_product_id: 'steklo-6-prozrachnoe', customer_id: 'UI-возврат', dimensions: {length_mm: 150, width_mm: 90}, quantity: 2, processing: {kind: 'none'}};
  let quote = await post(page, '/quotes', request); quote = await post(page, `/quotes/${quote.quote_id}/confirm`, {dataset_id, expected_revision: quote.revision, confirmed_by: 'UI-оператор'});
  let basket = await post(page, '/baskets', {dataset_id, customer_ref: request.customer_id, request_text: 'Две детали на двух зарезервированных кусках', lines: [{line_id: 'two-parts', text: 'Две детали 150×90 мм', request}]});
  const binding = {dataset_id, expected_version: basket.version, operator: 'UI-оператор', lines: [{line_id: 'two-parts', quote_id: quote.quote_id, quote_revision: quote.revision}]};
  const selection = await job(page, await post(page, `/baskets/${basket.basket_id}/selection`, binding));
  basket = await post(page, `/baskets/${basket.basket_id}/bind`, {...binding, selection_ref: selection.selection_ref, selection_version: selection.selection_version});
  for (const operation of ['confirm', 'reserve', 'warehouse-check', 'handover']) basket = await post(page, `/baskets/${basket.basket_id}/${operation}`, {dataset_id, expected_version: basket.version, operator: 'UI-оператор', note: 'Изолированная синтетическая проверка фактической формы и возврата'});
  expect(Object.keys(basket.reservation.remnant_versions)).toHaveLength(2);
  await page.goto(`/#/orders?basket_id=${basket.basket_id}`); await page.getByRole('button', {name: 'Проверить фактическое исполнение', exact: true}).click();
  for (let index = 0; index < 2; index++) {
    await page.getByLabel('Фактическая длина, мм', {exact: true}).nth(index).fill('70'); await page.getByLabel('Фактическая ширина, мм', {exact: true}).nth(index).fill('40');
    await page.getByText(`Уточнить фактическое размещение детали ${index + 1}`, {exact: true}).click();
    await page.getByLabel(`Деталь ${index + 1}: фактический кусок`, {exact: true}).selectOption('UI-RETURN-A');
    await page.getByLabel(`Деталь ${index + 1}: слева`, {exact: true}).fill(String(5 + index * 73)); await page.getByLabel(`Деталь ${index + 1}: снизу`, {exact: true}).fill('5');
    await page.getByLabel(`Деталь ${index + 1}: поворот`, {exact: true}).uncheck();
  }
  await page.getByLabel('Результат проверки / причина расхождения', {exact: true}).fill('Синтетический тест: все две детали изготовлены меньшей формы, второй кусок не обрабатывался');
  await page.getByRole('button', {name: 'Проверить последствия фактического расхода', exact: true}).click();
  await expect(page.getByText('Причина обязательна даже при одинаковой площади.', {exact: false})).toBeVisible();
  await expect(page.getByText('Кусок UI-RETURN-B · 180×120 мм · Явно осматриваемый тестовый стеллаж UI-RETURN-B', {exact: true})).toBeVisible();
  await page.getByLabel('Я сверил фактические детали и подтверждаю расход материала', {exact: true}).check(); await expect(page.getByRole('button', {name: 'Подтвердить фактический расход один раз', exact: true})).toBeDisabled();
  await page.getByLabel('Проверены, не обрабатывались; вернуть на склад', {exact: true}).check(); await page.getByLabel('Я сверил фактические детали и подтверждаю расход материала', {exact: true}).check();
  const accepted = page.waitForResponse(response => response.url().endsWith('/material-use') && response.request().method() === 'POST'); await page.getByRole('button', {name: 'Подтвердить фактический расход один раз', exact: true}).click(); const response = await accepted; expect(response.ok(), await response.text()).toBeTruthy(); const usage = await response.json();
  expect(usage.receipt.reservation_state).toBe('consumed_with_returns'); expect(usage.receipt.released_unused_remnant_ids).toEqual(['UI-RETURN-B']);
  expect((await (await page.request.get(`/api/v1/remnants/UI-RETURN-A?dataset_id=${dataset_id}`)).json()).status).toBe('consumed'); expect((await (await page.request.get(`/api/v1/remnants/UI-RETURN-B?dataset_id=${dataset_id}`)).json()).status).toBe('available');
  await expect(page.getByText('Без обработки возвращены на склад: UI-RETURN-B.', {exact: false})).toBeVisible();
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/actual-untouched-return.png')});
});

test('real recovery inspection UI: post-cut observation holds geometry and only an explicit verified false alarm resumes the same execution', async ({page}) => {
  const workspace = await setup(page, 'Повторный осмотр после первого реза'); const dataset_id = workspace.dataset_id;
  const {sheet, parent} = await handedOverOrder(page, dataset_id);
  const body = {dataset_id, subject_type: 'order', subject_id: sheet.order_id, expected_version: sheet.version, execution_ref: 'new', execution_version: 1, operator: 'UI-оператор', note: 'Синтетический реальный HTTP setup начатого производства'};
  const template = await post(page, '/cutting/execution-template', body); const source = await post(page, '/cutting/executions', {...body, parts: template.parts, placements: template.placements});
  const profile = {technology: 'guillotine_rectangular', equipment_ref: 'Синтетический подтверждённый профиль осмотра', kerf_mm: 0, confirmed_by: 'UI-оператор', note: 'Явное синтетическое подтверждение нулевой модели потерь'};
  const built = await post(page, '/cutting/cut-program', {dataset_id, execution_ref: source.execution_ref, execution_version: source.execution_version, remnant_id: parent.remnant_id, profile});
  const execution = await post(page, `/cutting/executions/${source.execution_ref}/production`, {dataset_id, expected_version: source.execution_version, programs: [built.program], output_sets: [], operator: 'UI-оператор', note: 'Синтетический setup программы для настоящего UI-осмотра'});
  await post(page, `/cutting/executions/${execution.execution_ref}/progress`, {dataset_id, expected_version: 0, completed_operations: {[parent.remnant_id]: 1}, operator: 'UI-оператор', note: 'Одна операторская операция, не датчик'});
  const original = await (await page.request.get(`/api/v1/remnants/${parent.remnant_id}?dataset_id=${dataset_id}`)).json();
  await page.getByRole('link', {name: 'Остатки и раскрой', exact: true}).click(); await page.getByText('Зарегистрировать изменение и проверить связанные действия', {exact: true}).click();
  const panel = page.getByText('Зарегистрировать изменение и проверить связанные действия', {exact: true}).locator('..');
  await panel.getByLabel('Наблюдаемый кусок', {exact: true}).selectOption(parent.remnant_id); await panel.getByLabel('Новая фактическая длина', {exact: true}).fill('30'); await panel.getByLabel('Новая фактическая ширина', {exact: true}).fill('20');
  await panel.getByLabel('Сотрудник, подтвердивший наблюдение', {exact: true}).fill('UI-повторный осмотр'); await panel.getByLabel('Основание наблюдения или решения', {exact: true}).fill('Синтетическое подозрение расхождения после первого реза, требуется повторный осмотр');
  await panel.getByLabel('Я проверил введённые сведения и подтверждаю выбранное действие', {exact: true}).check();
  const observed = page.waitForResponse(response => response.url().endsWith('/recovery/events') && response.request().method() === 'POST'); await panel.getByRole('button', {name: 'Зафиксировать наблюдение и проверить связи', exact: true}).click(); const event = await (await observed).json();
  expect(event.physical_reconciliation_required).toBe(true); expect(event.hold_active).toBe(true); expect(event.domain_change_applied).toBe(false);
  await expect(panel.getByRole('button', {name: 'Применить наблюдение после освобождения резерва', exact: true})).toHaveCount(0);
  const inspectButton = panel.getByRole('button', {name: 'Подтвердить повторный осмотр и отозвать ложное наблюдение', exact: true}); await expect(inspectButton).toBeDisabled();
  await panel.getByLabel('Повторный осмотр: длина', {exact: true}).fill('30'); await panel.getByLabel('Повторный осмотр: ширина', {exact: true}).fill('20'); await panel.getByLabel('Повторный осмотр: дефекты', {exact: true}).selectOption(original.defect ? 'yes' : 'no');
  await panel.getByLabel('Я повторно осмотрел материал и программу; исходное наблюдение было ошибочным', {exact: true}).check();
  const rejected = page.waitForResponse(response => response.url().endsWith('/inspect-retract') && response.request().method() === 'POST'); await inspectButton.click(); const conflict = await rejected; expect(conflict.status()).toBe(409); expect((await conflict.json()).code).toBe('INSPECTION_GEOMETRY_CHANGED');
  expect((await (await page.request.get(`/api/v1/remnants/${parent.remnant_id}?dataset_id=${dataset_id}`)).json()).dimensions).toEqual(original.dimensions);
  await panel.getByLabel('Повторный осмотр: длина', {exact: true}).fill(String(original.dimensions.length_mm)); await panel.getByLabel('Повторный осмотр: ширина', {exact: true}).fill(String(original.dimensions.width_mm));
  await panel.getByLabel('Основание наблюдения или решения', {exact: true}).fill('Синтетическая повторная проверка подтвердила старые факты и программу; первоначальный замер ошибочен'); await panel.getByLabel('Я повторно осмотрел материал и программу; исходное наблюдение было ошибочным', {exact: true}).check();
  const resolved = page.waitForResponse(response => response.url().endsWith('/inspect-retract') && response.request().method() === 'POST'); await inspectButton.click(); const response = await resolved; expect(response.ok(), await response.text()).toBeTruthy(); const result = await response.json(); expect(result.observation_retracted).toBe(true); expect(result.hold_active).toBe(false); expect(result.dimensions).toEqual({length_mm: 30, width_mm: 20});
  await expect(panel.getByText('Повторный осмотр подтверждён; можно продолжить сохранённое исполнение', {exact: true})).toBeVisible();
  await page.reload(); await page.getByText('Зарегистрировать изменение и проверить связанные действия', {exact: true}).click(); await page.getByLabel('Сохранённые изменения', {exact: true}).selectOption(event.event_id);
  await expect(page.getByText('Ложное наблюдение отозвано после осмотра.', {exact: false})).toBeVisible();
  const saved = await (await page.request.get(`/api/v1/cutting/executions/${execution.execution_ref}/production?dataset_id=${dataset_id}`)).json(); expect(saved.progress.completed_operations[parent.remnant_id]).toBe(1); expect(saved.execution_ref).toBe(execution.execution_ref);
  await page.getByText('Ложное наблюдение отозвано после осмотра.', {exact: false}).scrollIntoViewIfNeeded();
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/partial-observation-inspected.png')});
});

test('real decision checkpoint UI: cancel exposes the last valid sealed comparison without reload or typed identifiers', async ({page}) => {
  const workspace = await setup(page, 'Остановленный поиск и допустимый комплект'); const dataset_id = workspace.dataset_id;
  await job(page, await post(page, '/cutting/solve', {dataset_id, config: {profile: 'quick', time_limit_seconds: 2, workers: 1}}));
  await page.getByRole('link', {name: 'Остатки и раскрой', exact: true}).click(); await page.getByText('Сравнить цели и выбрать рабочий вариант', {exact: true}).click();
  const panel = page.getByText('Сравнить цели и выбрать рабочий вариант', {exact: true}).locator('..'); await panel.getByLabel('Бюджет поиска вариантов, секунд', {exact: true}).fill('30');
  const started = page.waitForResponse(response => response.url().endsWith('/cutting/scenarios/solve') && response.request().method() === 'POST'); await panel.getByRole('button', {name: 'Рассчитать полные варианты', exact: true}).click(); const pending = await (await started).json();
  await expect.poll(async () => {const state = await (await page.request.get(`/api/v1/jobs/${pending.job_id}`)).json(); return Boolean(state.last_valid_result?.scenario && state.state === 'running');}, {timeout: 25_000, intervals: [20, 50, 100]}).toBe(true);
  const cancelling = page.waitForResponse(response => response.url().includes(`/jobs/${pending.job_id}/cancel`) && response.request().method() === 'POST'); await panel.getByRole('button', {name: 'Остановить', exact: true}).click(); const cancelResponse = await cancelling; expect(cancelResponse.ok(), await cancelResponse.text()).toBeTruthy(); expect(new URL(cancelResponse.url()).searchParams.get('dataset_id')).toBe(dataset_id);
  let stopped: Record<string, any> = {}; await expect.poll(async () => {stopped = await (await page.request.get(`/api/v1/jobs/${pending.job_id}`)).json(); return stopped.state;}, {timeout: 35_000}).toBe('cancelled');
  const checkpoint = stopped.result?.scenario ?? stopped.last_valid_result?.scenario; expect(checkpoint.scenario_id).toBeTruthy();
  await expect(panel.getByLabel('Сохранённые сравнения', {exact: true})).toHaveValue(checkpoint.scenario_id);
  await expect(panel.getByLabel('Сохранённые сравнения', {exact: true}).locator(`option[value="${checkpoint.scenario_id}"]`)).toHaveCount(1);
  await expect(panel.getByText('Поиск остановлен. Открыт последний сохранённый допустимый комплект;', {exact: false})).toBeVisible(); await expect(panel.getByRole('table')).toBeVisible();
  const actual = await (await page.request.get(`/api/v1/cutting/scenarios/${checkpoint.scenario_id}?dataset_id=${dataset_id}`)).json(); expect(actual.state).toBe('ready'); expect(actual.alternatives.some((alternative: {plan: unknown}) => Boolean(alternative.plan))).toBe(true);
  expect((await (await page.request.get(`/api/v1/remnants?dataset_id=${dataset_id}&limit=200`)).json()).some((piece: {status: string}) => piece.status === 'reserved')).toBe(false);
  await panel.getByRole('table').scrollIntoViewIfNeeded();
  await page.screenshot({path: path.resolve(__dirname, '../evidence/next-stage/scenario-cancelled-checkpoint.png')});
});
