import {QueryClientProvider} from '@tanstack/react-query';
import {cleanup, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, it} from 'vitest';
import {createQueryClient} from '../App';
import {ApiProvider, makeApi} from '../api/context';
import type {Transport} from '../api/transport';
import {PlanQualityPanel} from '../features/cutting/PlanQualityPanel';

afterEach(cleanup);

it('submits an explicit background budget, polls the normal job and trusts only a refreshed certificate', async () => {
  let gets = 0; let payload: unknown;
  const report = {certificate_verified: true, feasible_area_mm2: 100, upper_bound_numerator_mm2: 200,
    denominator: 1, absolute_gap_numerator_mm2: 100, certified_area_optimal: false,
    scope_ru: 'Verified current snapshot', bound_by_material_numerator_mm2: {}, snapshot_sha256: 'current',
    objective: 'area', direction: 'maximize', lexicographic_stage: 1};
  const transport: Transport = {kind: 'http', request: async request => {
    if (request.path === '/plans/known-plan/quality-certificate/jobs') {
      payload = request.body;
      return {status: 202, headers: {}, body: {job_id: 'background-proof', dataset_id: 'known-dataset', state: 'queued', stage: 'queued'}};
    }
    if (request.path === '/jobs/background-proof') return {status: 200, headers: {}, body: {
      job_id: 'background-proof', dataset_id: 'known-dataset', state: 'completed', stage: 'completed',
      result: {report: {certified_area_optimal: true, feasible_area_mm2: 999999999}},
    }};
    gets++;
    return {status: 200, headers: {}, body: {report: {...report, scope_ru: gets > 1 ? 'Refreshed canonical snapshot' : report.scope_ru}}};
  }};
  render(<ApiProvider value={makeApi(transport)}><QueryClientProvider client={createQueryClient()}>
    <PlanQualityPanel datasetId="known-dataset" planId="known-plan" revision={7} materialNames={{}} inventoryVersion="stock-v1" />
  </QueryClientProvider></ApiProvider>);
  const details = screen.getByText('Проверяемая граница качества раскроя').closest('details')!;
  details.open = true; fireEvent(details, new Event('toggle'));
  expect(await screen.findByText('Verified current snapshot')).toBeVisible();
  fireEvent.change(screen.getByLabelText('Бюджет фонового уточнения, секунд'), {target: {value: '1'}});
  fireEvent.click(screen.getByRole('button', {name: 'Уточнить верхнюю границу в фоне'}));
  await waitFor(() => expect(payload).toEqual({dataset_id: 'known-dataset', revision: 7, budget_seconds: 1}));
  expect(await screen.findByText('Refreshed canonical snapshot')).toBeVisible();
  expect(screen.getByText('Оптимальность плана не доказана. Граница не является найденной раскладкой.')).toBeVisible();
  expect(gets).toBeGreaterThan(1);
});
