import {expect, test, type APIRequestContext} from '@playwright/test';
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import path from 'node:path';
import type {SaleCard} from '../../../apps/web/src/api/types';

const root = path.resolve(__dirname, '../../..');
const hash = (raw: Buffer) => crypto.createHash('sha256').update(raw).digest('hex');
const names = ['1_ostatki/materials.csv', '1_ostatki/stock_open.csv', '1_ostatki/orders_open.csv',
  '2_assistant_crm/questions_open.csv', '2_assistant_crm/dialogs_open.csv',
  '2_assistant_crm/applications_open.csv', '2_assistant_crm/ksm_knowledge_base.json'];
const columns = ['remnant_id', 'title', 'price_tg', 'description', 'target_buyer', 'top3_buyers'];

// Quoted commas, CRLF, embedded newlines and escaped quotes must survive a real download.
function csv(text: string): string[][] {
  const rows: string[][] = []; let row: string[] = []; let field = ''; let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if (char === '"') {
      if (quoted && text[i + 1] === '"') {field += '"'; i++;}
      else quoted = !quoted;
    } else if (!quoted && char === ',') {row.push(field); field = '';}
    else if (!quoted && (char === '\r' || char === '\n')) {
      if (char === '\r' && text[i + 1] === '\n') i++;
      row.push(field); rows.push(row); row = []; field = '';
    } else field += char;
  }
  if (quoted) throw new Error('Downloaded CSV has an unfinished quoted field.');
  if (field || row.length) {row.push(field); rows.push(row);}
  return rows;
}

function references(datasetId: string, cards: SaleCard[]) {
  return {dataset_id: datasetId, cards: cards.map(card => ({card_id: card.card_id as string, expected_version: card.version as number}))};
}

test('actual native CSV download, cached five-card selection cannot bypass reserve conflict; plan ID stays in closed support details', async ({browser, request, baseURL}, info) => {
  await fs.mkdir(info.outputDir, {recursive: true});
  const ownerFile = process.env.GLASSFLOW_E2E_OWNED_HOST_STATE;
  expect(ownerFile, 'Run through night_native_cards_browser.py; never target an unowned server.').toBeTruthy();
  const owner = JSON.parse(await fs.readFile(ownerFile as string, 'utf8'));
  expect(owner.scope).toBe('owned_frozen_cards_browser');
  expect(baseURL).toBe(`http://127.0.0.1:${owner.port}`);
  expect(owner.fresh_private_data).toBe(true);
  const stamp = JSON.parse(await fs.readFile(path.join(path.dirname(owner.exe), '_internal/glassflow/build-info.json'), 'utf8'));
  expect(hash(await fs.readFile(owner.exe))).toBe(owner.expected_exe_sha256);
  expect(stamp.commit).toBe(owner.expected_commit);
  expect(stamp.source_digest).toBe(owner.expected_source_digest);
  const fingerprints: Record<string, unknown> = {scope: 'automated_native_browser_targeted_not_human_not_full_release', owner,
    servedAssets: {}, inputs: {}, http: [], fixture: false, devStateInjection: false, providerCalls: 0};
  const post = async (api: APIRequestContext, route: string, data?: unknown) => {
    const response = await api.post('/api/v1' + route, {data, headers: {'Idempotency-Key': `cards-browser:${crypto.randomUUID()}`}});
    (fingerprints.http as unknown[]).push({method: 'POST', route, status: response.status(), sha256: hash(await response.body())});
    expect(response.ok(), await response.text()).toBeTruthy(); return response.json();
  };
  await request.get('/api/v1/session');
  const ready = await request.get('/api/v1/ready'); expect(ready.ok()).toBeTruthy();
  expect((await ready.json()).business_modules_ready).toBe(true);
  const html = await (await request.get('/')).text();
  for (const match of html.matchAll(/(?:src|href)="([^\"]+\.(?:js|css))"/g)) {
    const response = await request.get(match[1]); expect(response.ok()).toBeTruthy();
    const digest = hash(await response.body());
    expect(digest).toBe(stamp.files['apps/web/dist/' + match[1].replace(/^\//, '')]);
    (fingerprints.servedAssets as Record<string, string>)[match[1]] = digest;
  }
  const multipart: Record<string, {name: string; mimeType: string; buffer: Buffer}> = {};
  for (const [index, relative] of names.entries()) {
    const raw = await fs.readFile(path.join(root, 'inputs/PACK_for_teams', relative));
    multipart[`files${index}`] = {name: path.basename(relative), mimeType: relative.endsWith('.json') ? 'application/json' : 'text/csv', buffer: raw};
    (fingerprints.inputs as Record<string, string>)[path.basename(relative)] = hash(raw);
  }
  // FastAPI expects repeated "files" fields: Playwright's FormData preserves repetition.
  const upload = new FormData();
  for (const value of Object.values(multipart)) upload.append('files', new File([value.buffer], value.name, {type: value.mimeType}));
  const previewResponse = await request.post('/api/v1/imports/preview', {multipart: upload});
  expect(previewResponse.ok(), await previewResponse.text()).toBeTruthy();
  const preview = await previewResponse.json(); expect(preview.errors).toEqual([]);
  const source = await post(request, `/imports/${preview.import_id}/commit`, {name: 'Native browser original seven inputs', mode: 'source'});
  const inputHashes = fingerprints.inputs as Record<string, string>;
  expect(source.source_hashes).toEqual({materials: inputHashes['materials.csv'], stock: inputHashes['stock_open.csv'],
    orders: inputHashes['orders_open.csv'], questions: inputHashes['questions_open.csv'],
    dialogs: inputHashes['dialogs_open.csv'], applications: inputHashes['applications_open.csv'], kb: inputHashes['ksm_knowledge_base.json']});
  const workspace = await post(request, `/datasets/${source.dataset_id}/working-copy`, {name: 'Native browser working cards'});
  const d = workspace.dataset_id;
  const registryCsv = await fs.readFile(path.join(root, 'data/buyers/buyers.independent-v4.csv'));
  const registryEvidence = await fs.readFile(path.join(root, 'data/buyers/evidence.independent-v4.json'));
  expect(hash(registryCsv)).toBe('3d66b7e93e095bb7ec2c413e18a0981410664d2dc039b910d62d4dba79217717');
  expect(hash(registryEvidence)).toBe('cdb1a61138ffb846cd8153c577a8b2af2376c70ab06ba8d6e5c9fab65fad5be9');
  const importedRegistry = await request.post(`/api/v1/buyers/import?dataset_id=${d}`, {headers: {'Idempotency-Key': crypto.randomUUID()}, multipart: {
    file: {name: 'buyers.independent-v4.csv', mimeType: 'text/csv', buffer: registryCsv},
    evidence: {name: 'evidence.independent-v4.json', mimeType: 'application/json', buffer: registryEvidence}}});
  expect(importedRegistry.ok(), await importedRegistry.text()).toBeTruthy();
  const registry = await importedRegistry.json(); expect(registry.status).toBe('verified');
  const solve = await post(request, '/cutting/solve', {dataset_id: d, config: {profile: 'quick', time_limit_seconds: 1, workers: 1, minimum_free_remnants: 5}});
  await expect.poll(async () => (await (await request.get('/api/v1/jobs/' + solve.job_id)).json()).state, {timeout: 60_000}).toBe('completed');
  const job = await (await request.get('/api/v1/jobs/' + solve.job_id)).json();
  const plan = job.result; expect(plan.status).toBe('validated');
  fingerprints.dataset_id = d; fingerprints.plan_id = plan.plan_id; fingerprints.registry_version = registry.version;
  const fresh = await browser.newContext({baseURL, acceptDownloads: true, viewport: {width: 1366, height: 768}});
  try {
    const page = await fresh.newPage(); let downloadCount = 0;
    page.on('download', () => downloadCount++);
    await page.goto('/#/cutting');
    await page.locator('.start-dataset').filter({has: page.getByText(workspace.name, {exact: true})}).getByRole('radio').check();
    await page.getByRole('button', {name: 'Открыть выбранный набор', exact: true}).click();
    await page.getByRole('button', {name: `Подтвердить ревизию ${plan.revision}`, exact: true}).click();
    const dialog = page.getByRole('dialog', {name: 'Подтвердить план и резервы', exact: true});
    await expect(dialog.locator('.dialog-action')).toContainText(`Ревизия ${plan.revision}`);
    await expect(dialog.locator('.dialog-action')).not.toContainText(plan.plan_id);
    const support = dialog.locator('details').filter({hasText: 'Номер плана для поддержки'});
    expect(await support.getAttribute('open')).toBeNull();
    await expect(support.getByText(plan.plan_id, {exact: true})).toBeHidden();
    const closedAX = await dialog.ariaSnapshot(); expect(closedAX).not.toContain(plan.plan_id);
    await fs.writeFile(info.outputPath('plan-dialog-closed.ax.txt'), closedAX);
    await dialog.screenshot({path: info.outputPath('plan-dialog-closed.png')});
    await support.locator('summary').click();
    await expect(support.getByText(plan.plan_id, {exact: true})).toBeVisible();
    await fs.writeFile(info.outputPath('plan-dialog-open.ax.txt'), await dialog.ariaSnapshot());
    await dialog.screenshot({path: info.outputPath('plan-dialog-open.png')});
    await support.locator('summary').click();
    const committedResponse = page.waitForResponse(response => response.url().endsWith(`/plans/${plan.plan_id}/commit`) && response.request().method() === 'POST');
    await dialog.getByRole('button', {name: 'Подтвердить план', exact: true}).click();
    const committed = await committedResponse; expect(committed.ok(), await committed.text()).toBeTruthy();
    expect((await committed.json()).plan.status).toBe('committed'); await expect(dialog).toHaveCount(0);
    await post(request, '/sale-cards', {dataset_id: d, plan_id: plan.plan_id, plan_revision: plan.revision, buyer_registry_version: registry.version, factor: '0.50'});
    const cards = await (await request.get(`/api/v1/sale-cards?dataset_id=${d}`)).json() as SaleCard[];
    expect(cards).toHaveLength(5); expect(new Set(cards.map(card => card.remnant_id)).size).toBe(5);
    const body = references(d, cards);
    const apiCsv = await request.post('/api/v1/sale-cards/export', {data: body});
    expect(apiCsv.status(), await apiCsv.text()).toBe(200);
    const expectedBytes = await apiCsv.body();
    await page.getByRole('link', {name: 'Продажа остатков', exact: true}).click();
    const download = page.getByRole('button', {name: 'Скачать рабочие карточки CSV', exact: true});
    await expect(download).toBeEnabled();
    await expect(page.getByRole('checkbox', {name: /Включить в CSV:/})).toHaveCount(5);
    const downloading = page.waitForEvent('download');
    const exportResponse = page.waitForResponse(response => response.url().endsWith('/sale-cards/export') && response.request().method() === 'POST');
    await download.click();
    const actualDownload = await downloading; const exported = await exportResponse;
    expect(exported.status()).toBe(200); expect(exported.request().postDataJSON()).toEqual(body);
    expect(actualDownload.suggestedFilename()).toBe('GlassFlow-working-sale-cards.csv');
    const saved = info.outputPath('working-sale-cards.csv'); await actualDownload.saveAs(saved);
    const actualBytes = await fs.readFile(saved); expect(actualBytes.equals(expectedBytes)).toBe(true);
    const rows = csv(actualBytes.toString('utf8')); expect(rows[0]).toEqual(columns); expect(rows.slice(1)).toHaveLength(5);
    expect(new Set(rows.slice(1).map(row => row[0])).size).toBe(5);
    expect(rows.slice(1).every(row => row.length === 6 && new Set(row[5].split(';')).size === 3)).toBe(true);
    await fs.writeFile(info.outputPath('download-success.ax.txt'), await page.locator('body').ariaSnapshot());
    await download.scrollIntoViewIfNeeded(); await page.screenshot({path: info.outputPath('download-success.png')});
    const materialRows = csv(await fs.readFile(path.join(root, 'inputs/PACK_for_teams/1_ostatki/materials.csv'), 'utf8'));
    const materialById = new Map(materialRows.slice(1).map(row => [row[0], Object.fromEntries(materialRows[0].map((column, i) => [column, row[i]]))]));
    let victim: {remnant_id: string; material_id: string; version: number} | null = null;
    for (const card of cards) {
      const current = await (await request.get(`/api/v1/remnants/${card.remnant_id}?dataset_id=${d}`)).json();
      if (materialById.get(current.material_id)?.['закалённое'] === '0') {victim = current; break;}
    }
    expect(victim).not.toBeNull();
    await post(request, `/remnants/${victim!.remnant_id}/reserve`, {dataset_id: d, expected_version: victim!.version,
      material_id: victim!.material_id, dimensions: {length_mm: 100, width_mm: 100}, owner_context: 'browser-independent-new-reserve'});
    // No reload/refetch/dev-state injection: click the genuinely cached five-card selection.
    await expect(download).toBeEnabled();
    const rejectedResponse = page.waitForResponse(response => response.url().endsWith('/sale-cards/export') && response.request().method() === 'POST');
    await download.click(); const rejected = await rejectedResponse;
    expect(rejected.status()).toBe(409); expect(rejected.request().postDataJSON()).toEqual(body);
    expect((await rejected.json()).code).toBe('STALE_CARD');
    expect(rejected.headers()['content-type']).toContain('application/json');
    expect(rejected.headers()['content-disposition']).toBeUndefined();
    const error = page.getByRole('alert').filter({hasText: 'Экспорт рабочих карточек'});
    await expect(error.locator('p').first()).toContainText('Исходный кусок изменён или занят');
    await expect(download).toBeDisabled();
    await expect(page.getByText('Устарела — экспорт заблокирован', {exact: true}).first()).toBeVisible();
    expect(downloadCount).toBe(1);
    await fs.writeFile(info.outputPath('stale-refusal.ax.txt'), await page.locator('body').ariaSnapshot());
    await error.scrollIntoViewIfNeeded(); await page.screenshot({path: info.outputPath('stale-refusal.png')});
    fingerprints.result = {planDialog: 'PASS_closed_then_open_support_ID', download: 'PASS_actual_saved_bytes',
      csv_sha256: hash(actualBytes), rows: rows.length - 1, staleUiConflict: 'PASS_no_new_download', downloadCount,
      stale_request_uses_original_versions: true, stale_response: await rejected.json()};
  } finally {
    await fs.writeFile(info.outputPath('native-browser-evidence.json'), JSON.stringify(fingerprints, null, 2));
    await fresh.close();
  }
});
