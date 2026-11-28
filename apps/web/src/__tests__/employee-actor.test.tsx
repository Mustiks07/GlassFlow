import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {cleanup, fireEvent, render, screen} from '@testing-library/react';
import {afterEach, expect, it} from 'vitest';
import {ApiProvider, makeApi} from '../api/context';
import type {Transport} from '../api/transport';
import {MaterialUseReceiptSummary} from '../features/workplace/MaterialUseReceiptSummary';

afterEach(cleanup);

it.each([
  ['local-manager', 'Менеджер'],
  ['system', 'Приложение'],
  ['Сотрудник, указанный пользователем', 'Сотрудник, указанный пользователем'],
])('keeps receipt actor %s exact in diagnostics and readable in the main confirmation', async (operator, displayed) => {
  // A component-level HTTP mock, not a claim of actual material consumption.
  const transport: Transport = {kind: 'http', request: async () => ({status: 200, headers: {}, body: {
    operator, receipt: {released_unused_remnant_ids: ['R-RETURN']},
  }})};
  render(<QueryClientProvider client={new QueryClient({defaultOptions: {queries: {retry: false}}})}>
    <ApiProvider value={makeApi(transport)}><MaterialUseReceiptSummary datasetId="actor-dataset" usageId="actor-usage" /></ApiProvider>
  </QueryClientProvider>);
  const confirmation = await screen.findByRole('status');
  expect(confirmation).toHaveTextContent(`Ответственный: ${displayed}.`);
  if (operator !== displayed) expect(confirmation).not.toHaveTextContent(operator);
  const exactActor = screen.getByText(`Идентификатор сотрудника: ${operator}`);
  expect(exactActor).not.toBeVisible();
  fireEvent.click(screen.getByText('Сведения о сотруднике для поддержки'));
  expect(exactActor).toBeVisible();
});
