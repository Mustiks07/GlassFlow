import {useRef, useState} from 'react';
import type {components} from '../../../../../packages/contracts/schema';
import {useApi} from '../../api/context';
import {newIdempotencyKey} from '../../api/client';
import {Button, Details, ErrorState, StatusBadge} from '../../ui/kit';

export type IntentProposalValue = components['schemas']['IntentProposal'];
type Goal = components['schemas']['IntentPlanCreate']['goal'];
type Props = {
  datasetId: string;
  customerRef: string;
  operator: string;
  requestText: string;
  goal: Goal;
  compareVariants?: boolean;
  onAdopt: (proposal: IntentProposalValue) => void;
};

const STEP_LABELS: Record<string, string> = {
  calculate: 'Проверить параметры и цены', create_basket: 'Подтвердить цены и создать общую корзину',
  joint_selection: 'Подобрать материал совместно', compare_variants: 'Сравнить полные варианты',
  choose_variant: 'Выбрать совместный вариант', bind: 'Привязать выбранный план',
  confirm: 'Подтвердить всю корзину', reserve: 'Явно зарезервировать материал',
  warehouse_check: 'Лично проверить материал на складе', handover: 'Передать в работу',
};

/** A proposal only: adopting it never reserves material or confirms physical execution. */
export function IntentProposalPanel({datasetId, customerRef, operator, requestText, goal, compareVariants, onAdopt}: Props) {
  const {client} = useApi();
  const [allowAi, setAllowAi] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [result, setResult] = useState<{proposal: IntentProposalValue; signature: string} | null>(null);
  const retry = useRef<{signature: string; key: string} | null>(null);
  const body = {dataset_id: datasetId, customer_ref: customerRef.trim(), operator: operator.trim(),
    request_text: requestText.trim(), requested_goal: goal, allow_ai: allowAi,
    ...(compareVariants === undefined ? {} : {compare_variants: compareVariants})};
  const signature = JSON.stringify(body);
  const current = result?.signature === signature;
  const proposal = result?.proposal;
  async function prepare(fresh = false) {
    if (!body.customer_ref || !body.operator || !body.request_text) return;
    if (fresh || retry.current?.signature !== signature) retry.current = {signature, key: newIdempotencyKey()};
    setBusy(true); setError(null);
    try {
      const value = await client.post<IntentProposalValue>('/assistant/intent-proposals', body,
        {idempotencyKey: retry.current.key});
      if (value.dataset_id !== body.dataset_id || value.customer_ref !== body.customer_ref ||
          value.operator !== body.operator || value.request_text !== body.request_text) {
        throw new Error('Предложение относится к другому запросу. Подготовьте его заново.');
      }
      setResult({proposal: value, signature});
    } catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  return <Details summary="Помочь составить структуру задачи"><div className="stack">
    <p>Сначала получим предложение шагов. Цены и наличие проверит приложение; каждое действие затем подтверждается отдельно.</p>
    <label><input type="checkbox" checked={allowAi} disabled={busy} onChange={event => setAllowAi(event.target.checked)} />
      Попросить настроенную модель предложить структуру</label>
    <p>{allowAi ? 'Используется текущий разрешённый профиль модели. При сбое останется локальная структура той же задачи.' :
      'Локальная структура без обращения к модели.'}</p>
    <Button busy={busy} disabled={!body.customer_ref || !body.operator || !body.request_text} onClick={() => void prepare()}>
      Подготовить предложение шагов
    </Button>
    {proposal && <>
      <StatusBadge tone={proposal.origin === 'model' ? 'info' : proposal.origin === 'fallback' ? 'warn' : 'neutral'}>
        {proposal.origin === 'model' ? 'Структура предложена моделью' : proposal.origin === 'fallback' ?
          'Показана локальная структура' : 'Локальная структура'}
      </StatusBadge>
      {proposal.origin === 'fallback' && <p>Модель недоступна или её предложение не прошло проверку. Показан безопасный локальный вариант.</p>}
      <p>{proposal.notice_ru}</p>
      <ol>{proposal.draft.steps.map(step => <li key={step}>{STEP_LABELS[step] ?? 'Проверить действие'}</li>)}</ol>
      {proposal.lines.map((line, index) => <div key={line.line_id}><strong>Позиция {index + 1}</strong><p>{line.text}</p>
        {proposal.draft.missing_line_ids?.includes(line.line_id) && <p>Нужно уточнение: {line.clarification ?? 'Проверьте товар и параметры позиции.'}</p>}
      </div>)}
      {!current && <p role="alert">Запрос или ответственный изменились. Получите новое предложение перед использованием.</p>}
      <Button disabled={!current || busy} onClick={() => onAdopt(proposal)}>Использовать структуру для предпросмотра</Button>
      <Button busy={busy} onClick={() => void prepare(true)}>Получить новое предложение по актуальным данным</Button>
      <Details summary="Данные проверки для поддержки"><p>Источник: {proposal.origin}; вызовов модели: {proposal.model_call_count}.</p>
        <p>Версия прайса: {proposal.kb_version}; модель: {proposal.model_id ?? 'не использовалась'}.</p>
        <p>Причина локального варианта: {proposal.rejection_code ?? 'нет'}.</p>
      </Details>
    </>}
    {error != null && <ErrorState error={error} />}
  </div></Details>;
}
