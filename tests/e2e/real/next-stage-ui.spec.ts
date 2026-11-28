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
