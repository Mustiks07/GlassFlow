import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, expect, it } from 'vitest';
import { App, createQueryClient } from '../App';
import { makeApi } from '../api/context';
import { createFixtureTransport } from '../api/fixtures/transport';
import type { Transport, TransportRequest } from '../api/transport';
import type { DocumentOrderBundle, DocumentOrderDetail } from '../api/types';
import { useAppStore } from '../state/store';

// Fixture values exercise the client contract. Actual document calculations are verified through the server.
const dataset = 'ds-work-fixture';
const bundle: DocumentOrderBundle = {
  bundle_id: 'new-document-bundle', dataset_id: dataset, source_filename: 'example-positions.csv',
  source_sha256: 'a'.repeat(64), kb_version: 'verified-test-kb', order_count: 2, line_count: 3, warnings: [], calculation_policy: 'printed-order-v1',
};
const order: DocumentOrderDetail = {
  order_no: '00042', date: '2026-11-01', manager: 'Менеджер', customer: 'Учебный заказчик',
  line_count: 1, declared_total_tg: '400', computed_total_tg: '400', review_required: false,
  bundle_id: bundle.bundle_id, source_sha256: bundle.source_sha256, kb_version: bundle.kb_version, warnings: [],
  lines: [{
    line: 1, item: 'Образец стекла', code: 'fixture-line', unit: 'm2', pieces: 2,
    height_mm: '500', width_mm: '400', declared_qty: '0.40', computed_qty: '0.40',
    area_per_piece_m2: '0.20', declared_price_tg: '1000', computed_price_tg: '1000',
    declared_sum_tg: '400', computed_sum_tg: '400', declared_order_total_tg: '400',
    source_row: 2, price_source: 'kb', price_basis: 'fixture basis',
    evidence_ref: 'fixture-kb', perimeter_per_piece_m: null, edge_rate_per_m_tg: null,
    material_source_row: null, warnings: [],
  }],
};

const ok = (body: unknown) => ({ status: 200, headers: {}, body });

function transport(invalid = false) {
  const base = createFixtureTransport();
  const calls: TransportRequest[] = [];
  let imported = false;
  const api: Transport = {
    kind: 'fixture',
    request: async request => {
      if (!request.path.startsWith('/document-orders')) return base.request(request);
      calls.push(request);
      if (request.path === '/document-orders/import') {
        if (invalid) return {
          status: 422, headers: {}, body: {
            code: 'DOCUMENT_ROWS_INVALID', message_ru: 'Некоторые позиции не прошли проверку CSV.',
            field_errors: [{ field: 'rows.3.qty', reason: 'Укажите положительное количество.' }],
          },
        };
        imported = true;
        return ok(bundle);
      }
      if (request.path === '/document-orders/bundles') return ok(imported ? [bundle] : []);
      if (request.path === '/document-orders') return ok([order]);
      if (request.path === `/document-orders/bundles/${bundle.bundle_id}/orders/00042`) return ok(order);
      return { status: 404, headers: {}, body: { code: 'NOT_FOUND' } };
    },
  };
  return { api, calls };
}

beforeEach(() => {
  localStorage.clear();
  window.location.hash = '#/orders';
  useAppStore.setState({ datasetId: dataset, quoteDrafts: {}, reminderDrafts: {}, activePlanIds: {} });
});
afterEach(cleanup);

async function chooseCsv() {
  const input = await screen.findByLabelText('Учебный CSV с позициями заказов');
  const file = new File(['order,line\n00042,1'], 'example-positions.csv', { type: 'text/csv' });
  fireEvent.change(input, { target: { files: [file] } });
  fireEvent.click(screen.getByRole('button', { name: 'Загрузить документ' }));
  return file;
}

it('opens the document workflow and sends scoped multipart and exact order search', async () => {
  const { api, calls } = transport();
  render(<App api={makeApi(api)} queryClient={createQueryClient()} />);
  const entry = await screen.findByRole('link', { name: 'Документы заказов' });
  expect(entry).toHaveAttribute('href', '#/orders/documents');
  window.location.hash = entry.getAttribute('href')!;
  expect(await screen.findByRole('heading', { name: 'Документы заказов' })).toBeVisible();
  const file = await chooseCsv();
  expect(await screen.findByText('Заказы: 2 · позиции: 3')).toBeVisible();

  const upload = calls.find(call => call.path === '/document-orders/import');
  expect(upload?.method).toBe('POST');
  expect(upload?.form?.get('dataset_id')).toBe(dataset);
  expect((upload?.form?.get('file') as File).name).toBe(file.name);
  expect(upload?.headers['Idempotency-Key']).toBeTruthy();

  const search = await screen.findByRole('searchbox', { name: 'Номер заказа, заказчик или менеджер' });
  fireEvent.change(search, { target: { value: '00042' } });
  const detail = await screen.findByRole('region', { name: 'Заказ № 00042' });
  const table = within(detail).getByRole('region', { name: 'Позиции заказа № 00042' });
  expect(within(table).getByText('2 шт.')).toBeVisible();
  expect(within(table).getByText('0,40 м²')).toBeVisible();
  expect(within(table).getByText('0,20 м² за деталь')).toBeVisible();
  expect(within(table).getByText(/1.*000.*₸/, { selector: 'td' })).toBeVisible();
  const source = within(detail).getByText('Источник и база знаний').closest('details');
  expect(source).not.toHaveAttribute('open');
  expect(within(detail).getByText(bundle.source_sha256)).not.toBeVisible();
  expect(within(detail).queryByRole('button', { name: /зарезервировать|подтвердить/i })).not.toBeInTheDocument();
  await waitFor(() => expect(calls).toEqual(expect.arrayContaining([
    expect.objectContaining({ path: '/document-orders', query: { dataset_id: dataset, bundle_id: bundle.bundle_id, search: '00042' } }),
    expect.objectContaining({ path: `/document-orders/bundles/${bundle.bundle_id}/orders/00042`, query: { dataset_id: dataset } }),
  ])));
});

it('keeps document import and requests out of the immutable source', async () => {
  window.location.hash = '#/orders/documents';
  useAppStore.setState({ datasetId: 'ds-source-fixture' });
  const { api, calls } = transport();
  render(<App api={makeApi(api)} queryClient={createQueryClient()} />);
  expect(await screen.findByRole('heading', { name: 'Выберите рабочую копию' })).toBeVisible();
  expect(screen.getByRole('button', { name: 'Создать рабочую копию' })).toBeVisible();
  expect(screen.queryByLabelText('Учебный CSV с позициями заказов')).not.toBeInTheDocument();
  expect(calls).toEqual([]);
});

it('keeps row diagnostics visible when the server refuses the import', async () => {
  window.location.hash = '#/orders/documents';
  const { api } = transport(true);
  render(<App api={makeApi(api)} queryClient={createQueryClient()} />);
  await chooseCsv();
  expect(await screen.findByText(/Строка 3.*Укажите положительное количество/)).toBeVisible();
  expect(screen.queryByRole('searchbox', { name: 'Номер заказа, заказчик или менеджер' })).not.toBeInTheDocument();
});
