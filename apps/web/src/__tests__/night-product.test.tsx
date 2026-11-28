import { QueryClientProvider } from '@tanstack/react-query';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';
import { createQueryClient } from '../App';
import { ApiProvider, makeApi } from '../api/context';
import type { Transport } from '../api/transport';
import { PlanQualityPanel } from '../features/cutting/PlanQualityPanel';
import { ReleaseCheckPanel } from '../features/runs/ReleaseCheckPanel';

afterEach(cleanup);

it('hides the previous certificate while stock refreshes and never retains its badge after an owner conflict', async () => {
  let calls = 0;
  const transport: Transport = { kind: 'http', request: async () => {
    calls++;
    if (calls > 1) return { status: 409, headers: {}, body: { code: 'PLAN_OWNER_CONFLICT', message_ru: 'Владелец изменился', correlation_id: 'night' } };
    return { status: 200, headers: {}, body: { report: { certificate_verified: true, feasible_area_mm2: 100,
      upper_bound_numerator_mm2: 100, denominator: 1, absolute_gap_numerator_mm2: 0,
      certified_area_optimal: true, scope_ru: 'Original verified scope', bound_by_material_numerator_mm2: {},
      snapshot_sha256: 'first-stock', objective: 'area', direction: 'maximize', lexicographic_stage: 1 } } };
  } };
  const api = makeApi(transport); const cache = createQueryClient();
  const view = (inventoryVersion: string, inventoryChecking = false) => <ApiProvider value={api}><QueryClientProvider client={cache}>
    <PlanQualityPanel datasetId="changed-dataset" planId="same-plan" revision={1} materialNames={{}} inventoryVersion={inventoryVersion} inventoryChecking={inventoryChecking} />
  </QueryClientProvider></ApiProvider>;
  const rendered = render(view('first-stock'));
  const details = screen.getByText('Проверяемая граница качества раскроя').closest('details')!;
  details.open = true; fireEvent(details, new Event('toggle'));
  expect(await screen.findByText('Original verified scope')).toBeVisible();
  rendered.rerender(view('first-stock', true));
  expect(screen.queryByText('Original verified scope')).not.toBeInTheDocument();
  rendered.rerender(view('changed-owner-stock'));
  await waitFor(() => expect(calls).toBe(2));
  expect(await screen.findByText('Владелец изменился', { selector: 'p' })).toBeVisible();
  expect(screen.queryByText('Граница проверена независимым проверяющим')).not.toBeInTheDocument();
  expect(screen.queryByText('Original verified scope')).not.toBeInTheDocument();
});

it('shows OPEN and a separate contest rehearsal without claiming official acceptance', async () => {
  const transport: Transport = { kind: 'http', request: async () => ({ status: 200, headers: {}, body: {
    files_coherent: true, contest_accepted: false, items: [],
    sources: [{ role: 'open', scope: 'open', run_id: 'open-run', export_id: 'open-export', status: 'ready' },
      { role: 'contest', scope: 'rehearsal', run_id: 'different-run', export_id: 'different-export', status: 'ready' }],
  } }) };
  render(<ApiProvider value={makeApi(transport)}><ReleaseCheckPanel runId="different-run" /></ApiProvider>);
  const details = screen.getByText('Проверить готовность конкурсного комплекта').closest('details')!;
  details.open = true; fireEvent(details, new Event('toggle'));
  fireEvent.change(screen.getByLabelText('Архив конкурсного комплекта'), { target: { files: [new File(['synthetic'], 'test.zip', { type: 'application/zip' })] } });
  fireEvent.click(screen.getByRole('button', { name: 'Проверить файлы, числа и версии' }));
  expect(await screen.findByText('Открытый условный месяц: Готово')).toBeVisible();
  expect(screen.getByText('Конкурсные результаты: Готово')).toBeVisible();
  expect(screen.getByText(/учебная репетиция/)).toBeVisible();
  expect(screen.queryByText('официальный закрытый источник')).not.toBeInTheDocument();
});
