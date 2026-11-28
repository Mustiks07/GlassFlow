import { expect, test, type Page } from '@playwright/test';
import path from 'node:path';

async function post(page: Page, route: string, data?: unknown) {
  const response = await page.request.post('/api/v1' + route, { data,
    headers: { 'Idempotency-Key': `night-product:${Date.now()}:${Math.random()}` } });
  expect(response.ok(), await response.text()).toBeTruthy(); return response.json();
}

test('visible specific-remnant reminder pins quote compatibility; foreign reserve is local stale and can be rebound', async ({ page }) => {
  await page.goto('/#/workplace'); await page.request.get('/api/v1/session');
  const source = await post(page, '/datasets/demo');
  const d = await post(page, `/datasets/${source.dataset_id}/working-copy`, { name: 'Night actual reminder UI' });
  await page.reload(); await page.locator('#dataset-select').selectOption(d.dataset_id);
  await page.getByLabel(/Товар каталога/).selectOption('steklo-6-prozrachnoe');
  await page.getByLabel('Длина', { exact: true }).fill('450');
  await page.getByLabel('Ширина', { exact: true }).fill('370');
  await page.getByLabel(/Заказчик текущего предложения/).fill('VISIBLE-QUOTE-CUSTOMER');
  const calculation = page.waitForResponse(r => r.url().endsWith('/quotes') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Рассчитать', exact: true }).click();
  const quote = await (await calculation).json();
  const crm = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Кому показать этот расчёт', exact: true }) });
  await crm.getByRole('radio').first().check();
  await crm.getByText('Создать локальное напоминание', { exact: true }).click();
  const form = crm.locator('form');
  await form.getByLabel('Тип предмета').selectOption('specific_remnant');
  await expect(form.getByLabel('Сохранённый расчёт для проверки совместимости')).toHaveValue(quote.quote_id);
  await form.getByLabel('Свободный совместимый кусок').selectOption('R006');
  await form.getByLabel('Ответственный').fill('M2');
  await form.getByLabel('Срок по местному времени').fill('2027-01-01T10:00');
  const creation = page.waitForResponse(r => r.url().endsWith('/crm/reminders') && r.request().method() === 'POST');
  await form.getByRole('button', { name: 'Создать черновик напоминания' }).click();
  const response = await creation; expect(response.ok(), await response.text()).toBeTruthy();
  const payload = response.request().postDataJSON(); const reminder = await response.json();
  expect(payload.compatibility_ref).toBe(quote.quote_id);
  expect(payload.compatibility_version).toBe(quote.revision);
  expect(payload.subject_ref).toBe('R006'); expect(payload.subject_version).toBe(0);
  expect(payload.recipient_client_id).not.toBe(quote.customer_id);
  const good = await post(page, '/crm/reminders', { dataset_id: d.dataset_id,
    recipient_client_id: payload.recipient_client_id, source_app_ids: payload.source_app_ids,
    owner: 'M2', subject_type: 'interest', subject_ref: 'стекло', due_at: '2027-01-01T10:00:00+05:00' });
  await post(page, '/remnants/R006/reserve', { dataset_id: d.dataset_id, expected_version: 0,
    owner_context: 'independent-visible-test-manager', material_id: quote.material_id, dimensions: quote.dimensions });
  await page.goto('/#/clients');
  const staleRow = page.locator(`#reminder-${reminder.reminder_id}`);
  await expect(staleRow.getByText('Устарело', { exact: true })).toBeVisible();
  await expect(staleRow.getByRole('button', { name: 'Подтвердить', exact: true })).toHaveCount(0);
  const goodRow = page.locator(`#reminder-${good.reminder_id}`);
  await goodRow.getByRole('button', { name: 'Подтвердить', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Запланировать', exact: true }).click();
  await expect(goodRow.getByText('Запланировано', { exact: true })).toBeVisible();
  await staleRow.getByRole('button', { name: 'Подобрать новый предмет' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Сохранённый расчёт для проверки совместимости').selectOption(quote.quote_id);
  const pieceSelect = dialog.getByLabel('Свободный совместимый кусок');
  await expect(pieceSelect.locator('option[value="R006"]')).toHaveCount(0);
  await expect.poll(() => pieceSelect.locator('option').count()).toBeGreaterThan(1);
  await pieceSelect.selectOption({ index: 1 });
  await dialog.getByLabel('Срок по местному времени').fill('2027-01-02T10:00');
  await dialog.getByRole('button', { name: 'Создать черновик напоминания' }).click();
  await expect(dialog).toHaveCount(0);
  await expect(staleRow.getByText('Устарело', { exact: true })).toBeVisible();
  const saved = await (await page.request.get(`/api/v1/quotes/${quote.quote_id}?dataset_id=${d.dataset_id}`)).json();
  expect(saved.customer_id).toBe('VISIBLE-QUOTE-CUSTOMER');
  await expect(page.getByRole('button', { name: /Отправить клиенту|WhatsApp|SMS/ })).toHaveCount(0);
  await staleRow.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.resolve(__dirname, '../evidence/night-product-reminders.png') });
});

test('unknown requested service remains through form revision and reload until explicitly excluded', async ({ page }) => {
  await page.goto('/#/workplace'); await page.request.get('/api/v1/session');
  const source = await post(page, '/datasets/demo');
  const d = await post(page, `/datasets/${source.dataset_id}/working-copy`, { name: 'Night unknown service UI' });
  await page.reload(); await page.locator('#dataset-select').selectOption(d.dataset_id);
  const assistant = page.getByLabel('Текст запроса', { exact: true });
  await assistant.fill('Стекло прозрачное 6 мм, 500×300 мм, три детали с декоративной инкрустацией. Сколько за всё?');
  const replyResponse = page.waitForResponse(r => r.url().endsWith('/assistant/turns') && r.request().method() === 'POST');
  await assistant.press('Control+Enter');
  const reply = await (await replyResponse).json();
  expect(reply.quote.total_tg).toBeNull();
  expect(Number(reply.quote.known_subtotal_tg)).toBe(3600);
  await expect(page.getByText('Нужна цена запрошенных услуг', { exact: true })).toBeVisible();
  await expect(page.getByLabel('Вопрос для уточнения менеджеру')).toContainText('декоративной инкрустацией');
  await expect(page.getByRole('button', { name: /Подтвердить предложение \(рев/ })).toHaveCount(0);
  await page.getByLabel('Количество, шт').fill('4');
  const revisionResponse = page.waitForResponse(r => r.url().endsWith(`/quotes/${reply.quote.quote_id}/revise`) && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Пересчитать (новая ревизия)', exact: true }).click();
  const revised = await (await revisionResponse).json();
  expect(revised.total_tg).toBeNull(); expect(Number(revised.known_subtotal_tg)).toBe(4800);
  expect(revised.processing.unpriced_services).toEqual(reply.quote.processing.unpriced_services);
  await page.reload();
  await expect(page.getByText('Нужна цена запрошенных услуг', { exact: true })).toBeVisible();
  await expect(page.locator('.quote-total strong')).toHaveText('не определен');
  const exclusionResponse = page.waitForResponse(r => r.url().endsWith(`/quotes/${reply.quote.quote_id}/revise`) && r.request().method() === 'POST');
  await page.getByRole('button', { name: /Исключить «.*» из заявки/ }).click();
  const exclusion = await exclusionResponse; expect(exclusion.ok(), await exclusion.text()).toBeTruthy();
  const result = await exclusion.json();
  expect(result.processing.unpriced_services).toEqual([]);
  expect(Number(result.total_tg)).toBe(4800); expect(result.status).not.toBe('confirmed');
  await expect(page.locator('.quote-total strong')).toHaveText('4 800,00 ₸');
});
