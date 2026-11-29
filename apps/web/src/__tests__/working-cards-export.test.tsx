import {cleanup, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {afterEach, beforeEach, expect, it, vi} from 'vitest';
import {App, createQueryClient} from '../App';
import {makeApi} from '../api/context';
import {createFixtureTransport} from '../api/fixtures/transport';
import type {Transport, TransportRequest} from '../api/transport';
import {useAppStore} from '../state/store';

afterEach(() => {cleanup(); vi.restoreAllMocks();});
beforeEach(() => {
  window.localStorage.clear();
  useAppStore.setState({datasetId: 'ds-work-fixture', activePlanIds: {}, quoteDrafts: {}, reminderDrafts: {}});
  window.location.hash = '#/sales';
});

async function generate() {
  const start = await screen.findByRole('button', {name: 'Сгенерировать 5 карточек'});
  await waitFor(() => expect(start).toBeEnabled());
  fireEvent.click(start);
  fireEvent.click(await screen.findByRole('button', {name: 'Сгенерировать'}));
  await waitFor(() => expect(screen.getAllByLabelText(/Включить в CSV:/)).toHaveLength(5));
}

it('downloads the server CSV using exactly five selected card IDs and versions', async () => {
  const base = createFixtureTransport(); const sent: TransportRequest[] = []; const blobs: Blob[] = [];
  const transport: Transport = {kind: 'fixture', request: async request => {
    if (request.path === '/sale-cards/export') sent.push(request);
    return base.request(request);
  }};
  URL.createObjectURL = vi.fn(blob => {blobs.push(blob as Blob); return 'blob:working-cards-test';});
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  render(<App api={makeApi(transport)} queryClient={createQueryClient()} />);
  await generate();
  const download = screen.getByRole('button', {name: 'Скачать рабочие карточки CSV'});
  await waitFor(() => expect(download).toBeEnabled());
  const first = screen.getAllByLabelText(/Включить в CSV:/)[0];
  fireEvent.click(first); expect(download).toBeDisabled();
  fireEvent.click(first); expect(download).toBeEnabled();
  fireEvent.click(download);
  await waitFor(() => expect(sent).toHaveLength(1));
  await waitFor(() => expect(blobs).toHaveLength(1));
  const body = sent[0].body as {dataset_id: string; cards: {card_id: string; expected_version: number}[]};
  expect(body.dataset_id).toBe('ds-work-fixture');
  expect(body.cards).toHaveLength(5);
  expect(new Set(body.cards.map(card => card.card_id)).size).toBe(5);
  expect(body.cards.every(card => Number.isInteger(card.expected_version))).toBe(true);
  expect(blobs[0].type).toContain('text/csv');
  expect(sent[0].path).not.toContain('/runs/');
});

it('shows a real export conflict and refreshes stale cards instead of downloading cached CSV', async () => {
  const base = createFixtureTransport(); let failed = false;
  const transport: Transport = {kind: 'fixture', request: async request => {
    if (request.path === '/sale-cards/export') {
      failed = true;
      return {status: 409, headers: {}, body: {code: 'STALE_CARD', message_ru: 'Кусок занят. Обновите подбор и создайте карточки заново.'}};
    }
    const response = await base.request(request);
    if (failed && request.path === '/sale-cards' && request.method === 'GET') {
      response.body = (response.body as {status: string}[]).map((card, index) => index === 0 ? {...card, status: 'stale'} : card);
    }
    return response;
  }};
  URL.createObjectURL = vi.fn(() => 'blob:must-not-download');
  render(<App api={makeApi(transport)} queryClient={createQueryClient()} />);
  await generate();
  const download = screen.getByRole('button', {name: 'Скачать рабочие карточки CSV'});
  await waitFor(() => expect(download).toBeEnabled());
  fireEvent.click(download);
  expect(await screen.findByText('Кусок занят. Обновите подбор и создайте карточки заново.', {selector: 'p'})).toBeVisible();
  await waitFor(() => expect(download).toBeDisabled());
  expect(URL.createObjectURL).not.toHaveBeenCalled();
});
