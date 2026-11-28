import {cleanup, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {afterEach, expect, it, vi} from 'vitest';
import {ApiProvider, makeApi} from '../api/context';
import type {Transport, TransportRequest} from '../api/transport';
import {IntentProposalPanel, type IntentProposalValue} from '../features/workplace/IntentProposalPanel';

afterEach(cleanup);

function value(origin: IntentProposalValue['origin']): IntentProposalValue {
  return {dataset_id: 'workspace', customer_ref: 'Компания', operator: 'Менеджер', request_text: 'Два изделия',
    proposal_id: 'proposal', kb_version: 'kb-test', input_hash: 'hash', prompt_version: 'intent-proposal-v1',
    origin, model_call_count: origin === 'model' ? 1 : 0, provider: origin === 'model' ? 'scripted-test' : null,
    model_id: origin === 'model' ? 'test-model' : null, created_at: '2026-11-28T15:00:00Z',
    rejection_code: origin === 'fallback' ? 'provider_unavailable' : null,
    notice_ru: 'Предложение не резервирует и не списывает материал.', lines: [
      {line_id: 'line-1', text: 'Два изделия', request: null, quote: null, clarification: 'Уточните размер'}],
    draft: {goal: 'reserve', compare_variants: false, line_refs: ['line-1'], missing_line_ids: ['line-1'],
      steps: ['calculate', 'create_basket', 'joint_selection', 'bind', 'confirm', 'reserve']}};
}

function setup(origin: IntentProposalValue['origin']) {
  const requests: TransportRequest[] = [];
  const transport: Transport = {kind: 'fixture', request: async request => {
    requests.push(request);
    if (request.path === '/session') return {status: 200, headers: {}, body: {session_token: 'test-session'}};
    if (request.path === '/assistant/intent-proposals') return {status: 200, headers: {}, body: value(origin)};
    throw new Error('Unexpected mutation in a proposal-only component');
  }};
  const onAdopt = vi.fn();
  const api = makeApi(transport);
  const props = {datasetId: 'workspace', customerRef: 'Компания', operator: 'Менеджер', requestText: 'Два изделия',
    goal: 'reserve' as const, onAdopt};
  const view = render(<ApiProvider value={api}><IntentProposalPanel {...props} /></ApiProvider>);
  return {requests, onAdopt, props, api, ...view};
}

it('keeps AI opt-in off and adopts a local proposal without invoking a business mutation', async () => {
  const {requests, onAdopt} = setup('deterministic');
  fireEvent.click(screen.getByText('Помочь составить структуру задачи'));
  expect(screen.getByLabelText('Попросить настроенную модель предложить структуру')).not.toBeChecked();
  fireEvent.click(screen.getByRole('button', {name: 'Подготовить предложение шагов'}));
  expect(await screen.findByText('Локальная структура')).toBeVisible();
  expect(screen.getByText('Нужно уточнение: Уточните размер')).toBeVisible();
  fireEvent.click(screen.getByRole('button', {name: 'Использовать структуру для предпросмотра'}));
  expect(onAdopt).toHaveBeenCalledWith(value('deterministic'));
  const mutation = requests.filter(request => request.method !== 'GET');
  expect(mutation).toHaveLength(1);
  expect(mutation[0].path).toBe('/assistant/intent-proposals');
  expect(mutation[0].body).toMatchObject({allow_ai: false, customer_ref: 'Компания'});
});

it('labels an actual model proposal separately and blocks adoption after the customer changes', async () => {
  const {rerender, api, props, requests} = setup('model');
  fireEvent.click(screen.getByText('Помочь составить структуру задачи'));
  fireEvent.click(screen.getByLabelText('Попросить настроенную модель предложить структуру'));
  fireEvent.click(screen.getByRole('button', {name: 'Подготовить предложение шагов'}));
  expect(await screen.findByText('Структура предложена моделью')).toBeVisible();
  expect(requests.find(request => request.path === '/assistant/intent-proposals')?.body).toMatchObject({allow_ai: true});
  rerender(<ApiProvider value={api}><IntentProposalPanel {...props} customerRef="Другой клиент" /></ApiProvider>);
  await waitFor(() => expect(screen.getByRole('button', {name: 'Использовать структуру для предпросмотра'})).toBeDisabled());
  expect(screen.getByRole('alert')).toHaveTextContent('Запрос или ответственный изменились');
});

it('shows provider fallback as local rather than claiming a model success', async () => {
  setup('fallback');
  fireEvent.click(screen.getByText('Помочь составить структуру задачи'));
  fireEvent.click(screen.getByRole('button', {name: 'Подготовить предложение шагов'}));
  expect(await screen.findByText('Локальная структура после проверки модели')).toBeVisible();
  expect(screen.queryByText('Структура предложена моделью')).not.toBeInTheDocument();
});
