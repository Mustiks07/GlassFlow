import {cleanup, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {afterEach, beforeEach, expect, it} from 'vitest';
import {App, createQueryClient} from '../App';
import {makeApi} from '../api/context';
import {createFixtureTransport} from '../api/fixtures/transport';
import type {Transport} from '../api/transport';
import {useAppStore} from '../state/store';

afterEach(cleanup);
beforeEach(() => {
  window.localStorage.clear();
  useAppStore.setState({datasetId: 'ds-work-fixture', activePlanIds: {}, quoteDrafts: {}, reminderDrafts: {}});
  window.location.hash = '#/sales';
});

it('selects the newest dated registry independently of API/hash order and lets the employee choose an earlier version', async () => {
  const base = createFixtureTransport();
  const requested: string[] = [];
  const transport: Transport = {kind: 'fixture', request: async request => {
    if (request.path === '/buyers/registries') return {status: 200, headers: {}, body: [
      {version: 'a-new', created_at: '2026-11-28T12:00:00Z', status: 'verified'},
      {version: 'z-old', created_at: '2026-11-27T12:00:00Z', status: 'verified'},
    ]};
    if (request.path === '/buyers') {
      requested.push(String(request.query?.version));
      return base.request({...request, query: {...request.query, version: 'fixture-registry-1'}});
    }
    return base.request(request);
  }};
  render(<App api={makeApi(transport)} queryClient={createQueryClient()} />);
  const selector = await screen.findByLabelText('Версия реестра покупателей');
  await waitFor(() => expect(selector).toHaveValue('a-new'));
  await waitFor(() => expect(requested).toContain('a-new'));
  fireEvent.change(selector, {target: {value: 'z-old'}});
  await waitFor(() => expect(requested).toContain('z-old'));
});

it('does not report export readiness from five ready cards belonging to another plan or buyer registry', async () => {
  const base = createFixtureTransport();
  const transport: Transport = {kind: 'fixture', request: async request => {
    if (request.path === '/sale-cards' && request.method === 'GET') return {status: 200, headers: {}, body:
      Array.from({length: 5}, (_, index) => ({card_id: `history-${index}`, remnant_id: `R${index}`,
        title: 'Историческая карточка', description: 'Сохранена для истории', price_tg: '100',
        target_buyer: 'Организация', top3_buyers: ['Первая', 'Вторая', 'Третья'], status: 'ready',
        plan_id: 'different-plan', plan_revision: 1, buyer_registry_version: 'old-registry'})),
    };
    return base.request(request);
  }};
  render(<App api={makeApi(transport)} queryClient={createQueryClient()} />);
  expect(await screen.findByText('Экспорт заблокирован: готовы 0 из 5')).toBeVisible();
  expect(screen.queryByText('Экспорт разрешен')).not.toBeInTheDocument();
  expect(screen.getAllByText('Историческая карточка')).toHaveLength(5);
});
