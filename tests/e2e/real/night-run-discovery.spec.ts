import { expect, test } from '@playwright/test';
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import path from 'node:path';

const root = path.resolve(__dirname, '../../..');
const hash = (value: Buffer) => crypto.createHash('sha256').update(value).digest('hex');

test('clean browser discovers DB accepted run and keeps it downloadable when a newer partial run is selected', async ({ browser, page, baseURL }, info) => {
  await fs.mkdir(info.outputDir, {recursive: true});
  const reuse = process.env.GLASSFLOW_DISCOVERY_REUSE_STATE;
  let state: { source: {dataset_id: string; name: string}; run_id: string; partial_id: string; files: Record<string, string> };
  if (reuse) state = JSON.parse(await fs.readFile(reuse, 'utf8'));
  else {
    await page.goto('/#/runs'); await page.request.get('/api/v1/session');
    const post = async (route: string, data?: unknown) => {
      const response = await page.request.post('/api/v1' + route, {data, headers: {'Idempotency-Key': `discovery:${Date.now()}:${Math.random()}`}});
      expect(response.ok(), await response.text()).toBeTruthy(); return response.json();
    };
    const source = await post('/datasets/demo');
    const registry = await page.request.post(`/api/v1/buyers/import?dataset_id=${source.dataset_id}`, {
      headers: {'Idempotency-Key': `discovery-buyers:${Date.now()}`}, multipart: {
        file: {name: 'buyers.csv', mimeType: 'text/csv', buffer: await fs.readFile(path.join(root, 'data/buyers/buyers.independent-v3.csv'))},
        evidence: {name: 'evidence.json', mimeType: 'application/json', buffer: await fs.readFile(path.join(root, 'data/buyers/evidence.independent-v3.json'))},
      },
    });
    expect(registry.ok(), await registry.text()).toBeTruthy(); const buyers = await registry.json();
    expect(buyers.status).toBe('verified');
    const accepted = await post('/runs', {dataset_id: source.dataset_id, config_version: 'discovery-browser-proof',
      buyer_registry_version: buyers.version, ai_profile: 'local_limited', total_budget_seconds: 100, export_reserve_seconds: 20,
      solver_config: {profile: 'quick', time_limit_seconds: 1, workers: 1, minimum_free_remnants: 5}});
    await expect.poll(async () => (await (await page.request.get(`/api/v1/runs/${accepted.run_id}`)).json()).manifest.accepted_export_id, {timeout: 100_000}).toBeTruthy();
    const partial = await post('/runs', {dataset_id: source.dataset_id, config_version: 'discovery-new-partial', modules: ['crm'],
      total_budget_seconds: 60, export_reserve_seconds: 10});
    await expect.poll(async () => (await (await page.request.get(`/api/v1/runs/${partial.run_id}`)).json()).status, {timeout: 30_000}).not.toBe('running');
    expect((await post(`/runs/${partial.run_id}/export`)).status).toBe('partial');
    const delivered = await (await page.request.get(`/api/v1/runs/${accepted.run_id}/accepted-result`)).json();
    const manifest = await (await page.request.get(delivered.manifest_url)).json();
    state = {source, run_id: accepted.run_id, partial_id: partial.run_id, files: manifest.files};
    await fs.writeFile(info.outputPath('seed.json'), JSON.stringify(state, null, 2));
  }
  const clean = await browser.newContext({baseURL, acceptDownloads: true, viewport: {width: 1366, height: 768}});
  try {
    const fresh = await clean.newPage();
    await fresh.goto('/#/runs');
    const before = await fresh.evaluate(() => JSON.parse(localStorage.getItem('glassflow-ui-v1') ?? '{"state":{}}'));
    expect(Object.keys(before.state.lastRunIds ?? {})).toHaveLength(0);
    await fresh.locator('.start-dataset').filter({has: fresh.getByText(state.source.name, {exact: true})}).getByRole('radio').check();
    await fresh.getByRole('button', {name: 'Открыть выбранный набор'}).click();
    const selector = fresh.getByRole('combobox', {name: 'Сохранённый прогон', exact: true});
    await expect(selector).toHaveValue(state.run_id);
    await expect(selector.locator(`option[value="${state.partial_id}"]`)).toContainText('полного комплекта нет');
    const download = fresh.getByRole('link', {name: 'Скачать готовый результат', exact: true});
    await expect(download).toBeVisible();
    expect(await download.getAttribute('href')).toContain(state.run_id);
    await selector.selectOption({index: 0});
    await expect(selector).toHaveValue(state.partial_id);
    await expect(fresh.getByRole('heading', {name: 'Предыдущий принятый результат', exact: true})).toBeVisible();
    await expect(download).toBeVisible();
    expect(await download.getAttribute('href')).toContain(state.run_id);
    const metadata = await fresh.request.get(`/api/v1/runs/${state.run_id}/accepted-result`);
    expect(metadata.ok(), await metadata.text()).toBeTruthy();
    const delivery = await metadata.json();
    const savedManifest = await (await fresh.request.get(delivery.manifest_url)).json();
    const scoped = await fresh.request.get(`/api/v1/datasets/${state.source.dataset_id}/runs`);
    expect(scoped.ok()).toBeTruthy();
    const summaries = (await scoped.json()).runs;
    expect(summaries.map((row: {run_id: string}) => row.run_id)).toContain(state.run_id);
    expect(summaries.map((row: {run_id: string}) => row.run_id)).toContain(state.partial_id);
    const snapshot = await fresh.request.get(`/api/v1/datasets/${savedManifest.dataset_id}/runs`);
    expect((await snapshot.json()).runs.map((row: {run_id: string}) => row.run_id)).toEqual([state.run_id]);
    const other = await fresh.request.post(`/api/v1/datasets/${state.source.dataset_id}/working-copy`, {
      data: {name: 'Discovery other dataset scope control'}, headers: {'Idempotency-Key': `discovery-scope:${Date.now()}`},
    });
    expect(other.ok(), await other.text()).toBeTruthy();
    const otherId = (await other.json()).dataset_id;
    expect((await (await fresh.request.get(`/api/v1/datasets/${otherId}/runs`)).json()).runs).toEqual([]);
    expect((await fresh.request.get('/api/v1/datasets/unknown-dataset-discovery/runs')).status()).toBe(404);
    const verified: Record<string, string> = {};
    for (const [name, expected] of Object.entries(state.files)) {
      const response = await fresh.request.get(delivery.files[name]); expect(response.ok()).toBeTruthy();
      verified[name] = hash(await response.body()); expect(verified[name]).toBe(expected);
    }
    const pendingDownload = fresh.waitForEvent('download'); await download.click(); const artifact = await pendingDownload;
    const archivePath = await artifact.path(); expect(archivePath).toBeTruthy();
    const archiveHash = hash(await fs.readFile(archivePath!));
    expect(archiveHash).toBe(hash(await (await fresh.request.get(delivery.archive_url)).body()));
    let integrityProof = 'not_run_without_private_data_directory';
    const privateData = process.env.GLASSFLOW_DISCOVERY_DATA_DIR;
    if (privateData) {
      const target = path.join(privateData, 'exports', state.run_id, delivery.export_id, 'answers.csv');
      const original = await fs.readFile(target);
      expect(hash(original)).toBe(state.files['answers.csv']);
      try {
        await fs.writeFile(target, Buffer.concat([original, Buffer.from('\nprivate integrity negative control\n')]));
        const invalid = await fresh.request.get(`/api/v1/runs/${state.run_id}/accepted-result`);
        expect(invalid.status()).toBe(409); expect((await invalid.json()).code).toBe('EXPORT_INTEGRITY');
        const checked = fresh.waitForResponse(response => response.url().endsWith(`/runs/${state.run_id}/accepted-result`));
        await fresh.reload(); expect((await checked).status()).toBe(409);
        await expect(download).toHaveCount(0);
        integrityProof = 'actual_pinned_byte_tamper_409_and_no_cached_ready_link';
      } finally {await fs.writeFile(target, original);}
    }
    await fresh.reload(); await expect(download).toBeVisible();
    await fresh.getByRole('heading', {name: 'Сохранённые прогоны', exact: true}).scrollIntoViewIfNeeded();
    await fresh.screenshot({path: info.outputPath('restored-results.png')});
    await fs.writeFile(info.outputPath('fresh-browser-proof.json'), JSON.stringify({baseURL, fresh_context: true,
      prior_run_cache: before.state.lastRunIds ?? {}, source_id: state.source.dataset_id, accepted_run: state.run_id,
      selected_partial: state.partial_id, verified_files: verified, archive_sha256: archiveHash,
      source_snapshot_other_dataset_scope: 'passed', integrity: integrityProof}, null, 2));
  } finally {await clean.close();}
});

test('visible background certificate action uses a tiny real plan and explicit one-second proof budget', async ({page}, info) => {
  await fs.mkdir(info.outputDir, {recursive: true});
  await page.goto('/#/cutting'); await page.request.get('/api/v1/session');
  const post = async (route: string, data?: unknown) => {
    const response = await page.request.post('/api/v1' + route, {data, headers: {'Idempotency-Key': `tiny-proof:${Date.now()}:${Math.random()}`}});
    expect(response.ok(), await response.text()).toBeTruthy(); return response.json();
  };
  const relatives = ['1_ostatki/materials.csv', '1_ostatki/stock_open.csv', '1_ostatki/orders_open.csv',
    '2_assistant_crm/ksm_knowledge_base.json', '2_assistant_crm/questions_open.csv',
    '2_assistant_crm/dialogs_open.csv', '2_assistant_crm/applications_open.csv'];
  const files = await Promise.all(relatives.map(async relative => {
    let buffer = await fs.readFile(path.join(root, 'inputs/PACK_for_teams', relative));
    if (relative.endsWith('stock_open.csv')) buffer = Buffer.from('remnant_id,material_id,длина_мм,ширина_мм,возраст_дней,дефект,место\r\nPROOF-R,clear-6,200,150,20,0,Учебный стеллаж\r\n');
    if (relative.endsWith('orders_open.csv')) buffer = Buffer.from('order_id,part_id,material_id,длина_мм,ширина_мм,премиум,тип_изделия\r\nPROOF-O,PROOF-P,clear-6,30,20,0,Учебная деталь\r\n');
    return {name: 'files', file: {name: path.basename(relative), mimeType: 'application/octet-stream', buffer}};
  }));
  const form = new FormData();
  for (const entry of files) form.append('files', new File([new Uint8Array(entry.file.buffer)], entry.file.name));
  const previewResponse = await page.request.post('/api/v1/imports/preview', {multipart: form});
  expect(previewResponse.ok(), await previewResponse.text()).toBeTruthy();
  const preview = await previewResponse.json(); expect(preview.errors).toEqual([]);
  const source = await post(`/imports/${preview.import_id}/commit`, {name: 'Tiny real background proof source'});
  const workspace = await post(`/datasets/${source.dataset_id}/working-copy`, {name: `Tiny background proof workspace ${new Date().toISOString()}`});
  const solve = await post('/cutting/solve', {dataset_id: workspace.dataset_id,
    config: {profile: 'quick', time_limit_seconds: 1, workers: 1, minimum_free_remnants: 0}});
  await expect.poll(async () => (await (await page.request.get(`/api/v1/jobs/${solve.job_id}`)).json()).state, {timeout: 30_000}).toBe('completed');
  const plan = (await (await page.request.get(`/api/v1/jobs/${solve.job_id}`)).json()).result;
  await page.reload();
  await page.locator('.start-dataset').filter({has: page.getByText(workspace.name, {exact: true})}).getByRole('radio').check();
  await page.getByRole('button', {name: 'Открыть выбранный набор'}).click();
  const summary = page.getByText('Проверяемая граница качества раскроя', {exact: true});
  let certificateGets = 0;
  page.on('response', response => {if (response.url().includes(`/plans/${plan.plan_id}/quality-certificate?`) && response.request().method() === 'GET') certificateGets++;});
  const initialCertificate = page.waitForResponse(response => response.url().includes(`/plans/${plan.plan_id}/quality-certificate?`) && response.request().method() === 'GET');
  await summary.click(); expect((await initialCertificate).ok()).toBeTruthy();
  const initialGets = certificateGets;
  const action = page.getByRole('button', {name: 'Уточнить верхнюю границу в фоне', exact: true});
  await expect(action).toBeEnabled();
  await page.getByLabel('Бюджет фонового уточнения, секунд').fill('1');
  const sent = page.waitForResponse(response => response.url().endsWith(`/plans/${plan.plan_id}/quality-certificate/jobs`) && response.request().method() === 'POST');
  await action.click(); const submitted = await sent; expect(submitted.status()).toBe(202);
  expect(submitted.request().postDataJSON()).toEqual({dataset_id: workspace.dataset_id, revision: plan.revision, budget_seconds: 1});
  const job = await submitted.json();
  await expect.poll(async () => (await (await page.request.get(`/api/v1/jobs/${job.job_id}`)).json()).state, {timeout: 20_000}).toBe('completed');
  await expect(page.locator('.job-panel').filter({hasText: 'Фоновое уточнение верхней границы'})).toContainText('Завершено');
  await expect.poll(() => certificateGets).toBeGreaterThan(initialGets);
  const final = await (await page.request.get(`/api/v1/plans/${plan.plan_id}?dataset_id=${workspace.dataset_id}`)).json();
  expect(final.revision).toBe(plan.revision); expect(final.placements).toEqual(plan.placements);
  await summary.scrollIntoViewIfNeeded();
  await summary.locator('..').screenshot({path: info.outputPath('background-proof-visible.png')});
  await fs.writeFile(info.outputPath('background-proof.json'), JSON.stringify({dataset_id: workspace.dataset_id,
    plan_id: plan.plan_id, proof_job: job.job_id, budget_seconds: 1, current_certificate_gets: certificateGets,
    layout_unchanged: true, automated_not_human: true}, null, 2));
});
