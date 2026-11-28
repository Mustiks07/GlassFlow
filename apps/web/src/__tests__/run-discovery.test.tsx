import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it } from 'vitest';
import { App, createQueryClient } from '../App';
import { makeApi } from '../api/context';
import { createFixtureTransport } from '../api/fixtures/transport';
import type { Transport } from '../api/transport';
import { useAppStore } from '../state/store';

beforeEach(() => {
  localStorage.clear(); window.location.hash = '#/runs';
  useAppStore.setState({datasetId: 'ds-work-fixture', lastRunIds: {'ds-work-fixture': 'foreign-old-browser-id'},
    quoteDrafts: {}, reminderDrafts: {}, activePlanIds: {}});
});
afterEach(cleanup);

function transport(failOpen = false) {
  const fixture = createFixtureTransport(); const paths: string[] = [];
  const value: Transport = {kind: 'fixture', request: async request => {
    paths.push(request.path);
    if (request.path === '/datasets/ds-work-fixture/runs') return {status: 200, headers: {}, body: {dataset_id: 'ds-work-fixture', runs: [
      {run_id: 'newer-partial', dataset_id: 'second-snapshot', source_dataset_id: 'ds-work-fixture', created_at: '2026-11-29T01:00:00Z', status: 'partial', accepted_export_id: null, missing_modules: ['quality']},
      {run_id: 'older-accepted', dataset_id: 'first-snapshot', source_dataset_id: 'ds-work-fixture', created_at: '2026-11-29T00:00:00Z', status: 'completed', accepted_export_id: 'pinned-one', missing_modules: []},
    ]}};
    if (request.path === '/runs/older-accepted/accepted-result') return failOpen ?
      {status: 409, headers: {}, body: {code: 'EXPORT_INTEGRITY', message_ru: 'Принятые файлы изменены', correlation_id: 'test'}} :
      {status: 200, headers: {}, body: {archive_url: '/accepted-pinned.zip', registry_url: null, manifest_url: '/manifest.json', actual_solver: {profile: 'quick', time_limit_seconds: 1}, requested_solver: {profile: 'quick', time_limit_seconds: 1}, files: {}}};
    if (['/runs/older-accepted', '/runs/newer-partial'].includes(request.path)) return {status: 200, headers: {}, body: {
      manifest: {dataset_id: request.path.endsWith('newer-partial') ? 'second-snapshot' : 'first-snapshot', modules: [],
        ...(request.path.endsWith('older-accepted') ? {accepted_export_id: 'pinned-one'} : {})},
      status: request.path.endsWith('newer-partial') ? 'partial' : 'completed', jobs: [], missing_modules: [],
    }};
    return fixture.request(request);
  }};
  return {value, paths};
}

it('discovers the accepted run from the DB and never requests a foreign remembered ID', async () => {
  const {value, paths} = transport();
  render(<App api={makeApi(value)} queryClient={createQueryClient()} />);
  const selection = await screen.findByRole('combobox', {name: 'Сохранённый прогон'});
  await waitFor(() => expect(selection).toHaveValue('older-accepted'));
  expect(await screen.findByRole('link', {name: 'Скачать готовый результат'})).toHaveAttribute('href', '/accepted-pinned.zip');
  fireEvent.change(selection, {target: {value: 'newer-partial'}});
  expect(await screen.findByRole('heading', {name: 'Предыдущий принятый результат'})).toBeVisible();
  expect(screen.getByRole('link', {name: 'Скачать готовый результат'})).toHaveAttribute('href', '/accepted-pinned.zip');
  expect(paths.some(p => p.includes('foreign-old-browser-id'))).toBe(false);
});

it('does not turn a discovered reference into a download when canonical bytes fail integrity', async () => {
  const {value} = transport(true);
  render(<App api={makeApi(value)} queryClient={createQueryClient()} />);
  expect(await screen.findByText('Принятые файлы изменены', {selector: 'p'})).toBeVisible();
  expect(screen.queryByRole('link', {name: 'Скачать готовый результат'})).not.toBeInTheDocument();
});
