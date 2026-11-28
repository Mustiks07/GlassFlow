import {useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import type {CatalogProduct, Dataset} from '../../api/types';
import {useApi} from '../../api/context';
import {newIdempotencyKey} from '../../api/client';
import {formatDateTime, formatMoney} from '../../lib/format';
import {emptyQuoteDraft, type QuoteDraft} from '../../state/store';
import {href} from '../../state/router';
import {Button, Details, ErrorState, Panel, StatusBadge} from '../../ui/kit';
import {errorAction, humanText} from '../../ui/human';
import {isMutable} from '../shell/dataset';
import {buildRequest} from './QuotePanel';

type Plan = components['schemas']['IntentPlan'];
type Line = components['schemas']['IntentLine'];
type Goal = components['schemas']['IntentPlanCreate']['goal'];
const STATES: Record<string, string> = {needs_clarification: 'Нужно уточнение', preview: 'Предварительный план', running: 'Выполняется', blocked: 'Требуется проверка', completed: 'Цель достигнута', stale: 'Данные изменились'};
const STEP_STATES: Record<string, string> = {pending: 'Ожидает', ready: 'Можно подтвердить', waiting: 'Выполняется задание', blocked: 'Сначала предыдущие шаги', completed: 'Выполнено', error: 'Нужна проверка'};

export function IntentPlanPanel({dataset}: {dataset: Dataset}) {
  const {client, api} = useApi(); const query = {dataset_id: dataset.dataset_id};
  const [open, setOpen] = useState(false);
  const saved = useQuery({queryKey: ['intent-plans', dataset.dataset_id], enabled: open, queryFn: () => client.get<Plan[]>('/assistant/intent-plans', {query})});
  const [customer, setCustomer] = useState(''); const [operator, setOperator] = useState(''); const [text, setText] = useState(''); const [goal, setGoal] = useState<Goal>('prepare_offer');
  const [plan, setPlan] = useState<Plan | null>(null); const [note, setNote] = useState(''); const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false); const [error, setError] = useState<unknown>(null); const [key, setKey] = useState(newIdempotencyKey);
  const catalog = useQuery({queryKey: ['intent-catalog', dataset.dataset_id, plan?.kb_version], enabled: Boolean(open && plan), queryFn: () => api.listCatalog(dataset.dataset_id, plan!.kb_version)});
  const owner = plan && customer.trim() === plan.customer_ref && operator.trim() === plan.operator;
  async function apply(operation: 'create' | 'preview' | 'confirm', step?: string, retry = false) {
    setBusy(true); setError(null);
    try {
      const route = operation === 'create' ? '/assistant/intent-plans' : `/assistant/intent-plans/${encodeURIComponent(plan!.plan_id)}/${operation}`;
      const body = operation === 'create' ? {dataset_id: dataset.dataset_id, customer_ref: customer.trim(), operator: operator.trim(), request_text: text.trim(), goal}
        : {dataset_id: dataset.dataset_id, customer_ref: customer.trim(), operator: operator.trim(), expected_version: plan!.version, ...(operation === 'confirm' ? {step_id: step, human_confirmed: checked, expected_basket_version: plan!.basket_version, note: note.trim(), retry_failed: retry} : {})};
      setPlan(await client.post<Plan>(route, body, {idempotencyKey: key})); setChecked(false); setKey(newIdempotencyKey()); await saved.refetch();
    } catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  return <Panel title="Связанный план заявки" subtitle="Уточнения, цены, общая корзина, резерв и передача — проверяемые шаги с отдельным подтверждением.">
    <details className="details" onToggle={event => setOpen(event.currentTarget.open)}><summary>Открыть пошаговый план работы</summary>{open && <div className="stack">
      <StatusBadge tone="neutral">Локальный типизированный план · без вызова модели</StatusBadge>
      <label>Сохранённые планы заявки<select aria-label="Сохранённые планы заявки" value={plan?.plan_id ?? ''} onChange={event => {const selected = saved.data?.find(row => row.plan_id === event.target.value) ?? null; setPlan(selected); if (selected) setCustomer(selected.customer_ref); setChecked(false); setKey(newIdempotencyKey());}}><option value="">Новый план</option>{saved.data?.map(row => <option key={row.plan_id} value={row.plan_id}>{row.customer_ref} · {formatDateTime(row.created_at)} · {STATES[row.state]}</option>)}</select></label>
      <div className="form-grid"><label>Клиент или компания<input aria-label="План заявки: клиент" value={customer} onChange={event => {setCustomer(event.target.value); setChecked(false); setKey(newIdempotencyKey());}} /></label><label>Ответственный сотрудник<input aria-label="План заявки: сотрудник" value={operator} onChange={event => {setOperator(event.target.value); setChecked(false); setKey(newIdempotencyKey());}} /></label></div>
      {!plan && <><label>Запрос для пошагового плана<textarea aria-label="Запрос для пошагового плана" value={text} onChange={event => {setText(event.target.value); setKey(newIdempotencyKey());}} placeholder="Одна позиция на строку; неизвестные параметры уточним отдельно" /></label><label>Цель работы<select aria-label="Цель работы" value={goal} onChange={event => {setGoal(event.target.value as Goal); setKey(newIdempotencyKey());}}><option value="prepare_offer">Подготовить совместное предложение</option><option value="reserve">Дойти до резерва</option><option value="handover">Передать в работу складу</option></select></label><Button busy={busy} disabled={!isMutable(dataset) || !customer.trim() || !operator.trim() || !text.trim()} onClick={() => void apply('create')}>Подготовить план заявки</Button></>}
      {plan && <><StatusBadge tone={plan.state === 'completed' ? 'ok' : plan.state === 'needs_clarification' || plan.state === 'stale' ? 'warn' : 'info'}>{STATES[plan.state]}</StatusBadge><p>{plan.notice_ru}</p><p>Ответственный: {plan.operator}. Итог всех строк: <strong>{plan.total_tg == null ? 'Неизвестен — есть неуточнённые параметры' : formatMoney(plan.total_tg)}</strong>{plan.total_tg == null && plan.known_subtotal_tg != null ? `; известная часть: ${formatMoney(plan.known_subtotal_tg)}` : ''}.</p>
        {!owner && <p role="alert">Продолжить этот план может его ответственный сотрудник для исходного клиента. Проверьте поля выше.</p>}
        {plan.lines.map((line, index) => <section className="stack" key={`${line.line_id}:${plan.version}`} aria-label={`Строка плана ${index + 1}`}><h3>Позиция {index + 1}</h3><p>{line.text}</p><p>{line.quote?.product_name ?? 'Товар нужно уточнить'} · {line.quote?.total_tg == null ? 'Итог неизвестен' : formatMoney(line.quote.total_tg)}</p>{line.clarification && <p role="alert">{humanText(line.clarification)}</p>}<IntentLineEditor dataset={dataset} plan={plan} line={line} index={index} products={catalog.data ?? []} enabled={Boolean(owner) && !plan.basket_id} onSaved={value => {setPlan(value); setChecked(false); setKey(newIdempotencyKey()); void saved.refetch();}} /></section>)}
        <ol className="stack" aria-label="Шаги плана">{plan.steps.map(step => <li key={step.step_id}><strong>{step.label_ru}</strong> · {STEP_STATES[step.status ?? 'pending']}<p>{step.expected_effect_ru}</p>{step.status === 'error' && <p>{errorAction(step.error_code)}</p>}{step.status === 'ready' && step.requires_confirmation && <Button busy={busy} disabled={!owner || !checked} onClick={() => void apply('confirm', step.step_id)}>{step.label_ru}</Button>}{step.status === 'error' && step.operation === 'joint_selection' && <Button busy={busy} disabled={!owner || !checked} onClick={() => void apply('confirm', step.step_id, true)}>Повторить совместный подбор после ошибки</Button>}</li>)}</ol>
        <label>Заметка проверки<input aria-label="План заявки: заметка проверки" value={note} onChange={event => {setNote(event.target.value); setChecked(false); setKey(newIdempotencyKey());}} /></label>
        <label><input type="checkbox" checked={checked} disabled={!owner} onChange={event => setChecked(event.target.checked)} /> Я проверил результат и подтверждаю только выбранный следующий шаг</label>
        <Button busy={busy} disabled={!owner} onClick={() => void apply('preview')}>{plan.steps.some(step => step.status === 'waiting') ? 'Проверить готовность задания и продолжить' : 'Перепроверить факты и план'}</Button>
        {plan.basket_id && <a className="btn btn-secondary" href={href('orders', null, {basket_id: plan.basket_id})}>Открыть общую корзину в разделе «Заказы и склад»</a>}
        <Details summary="Версии и результаты для поддержки"><p>Версия плана {plan.version}; версия корзины {plan.basket_version ?? 'ещё не создана'}</p>{plan.steps.map(step => <pre className="pre" key={step.step_id}>{JSON.stringify({step: step.step_id, result: step.result}, null, 2)}</pre>)}</Details>
      </>}
      {(error ?? saved.error ?? catalog.error) != null && <ErrorState error={error ?? saved.error ?? catalog.error} />}
    </div>}</details>
  </Panel>;
}

function IntentLineEditor({dataset, plan, line, index, products, enabled, onSaved}: {dataset: Dataset; plan: Plan; line: Line; index: number; products: CatalogProduct[]; enabled: boolean; onSaved: (plan: Plan) => void}) {
  const {client} = useApi();
  const [draft, setDraft] = useState<QuoteDraft>(() => ({...emptyQuoteDraft, request: line.text, customerId: plan.customer_ref,
    catalogProductId: line.request?.catalog_product_id ?? '', length: line.request?.dimensions ? String(line.request.dimensions.length_mm) : '', width: line.request?.dimensions ? String(line.request.dimensions.width_mm) : '', quantity: line.request?.quantity == null ? '' : String(line.request.quantity), priceBasis: line.request?.price_basis ?? 'auto', processing: line.request?.processing?.kind ?? 'none', sides: line.request?.processing?.sides ?? 'all', selectedSides: line.request?.processing?.selected_sides ?? []}));
  const [busy, setBusy] = useState(false); const [error, setError] = useState<unknown>(null); const [key, setKey] = useState(newIdempotencyKey);
  const [premium, setPremium] = useState(line.request?.premium ?? false);
  const built = buildRequest(draft, dataset.dataset_id, plan.kb_version);
  function edit(field: keyof QuoteDraft, value: string | string[]) {setDraft(current => ({...current, [field]: value})); setKey(newIdempotencyKey());}
  async function save() {
    if (!built.request) return; setBusy(true); setError(null);
    try {const response = await client.request<Plan>('PUT', `/assistant/intent-plans/${encodeURIComponent(plan.plan_id)}/lines/${encodeURIComponent(line.line_id)}`, {body: {dataset_id: dataset.dataset_id, expected_version: plan.version, customer_ref: plan.customer_ref, operator: plan.operator, text: draft.request, request: {...built.request, premium}}, idempotencyKey: key}); onSaved(response.data);} catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  return <Details summary={`Уточнить параметры позиции ${index + 1}`}><div className="stack"><div className="form-grid">
    <label>Товар<select aria-label={`Позиция ${index + 1}: товар`} value={draft.catalogProductId} disabled={!enabled} onChange={event => edit('catalogProductId', event.target.value)}><option value="">Выберите товар</option>{products.map(product => <option key={product.catalog_product_id} value={product.catalog_product_id}>{product.name}</option>)}</select></label>
    <label>Длина<input aria-label={`Позиция ${index + 1}: длина`} value={draft.length} disabled={!enabled} onChange={event => edit('length', event.target.value)} /></label><label>Ширина<input aria-label={`Позиция ${index + 1}: ширина`} value={draft.width} disabled={!enabled} onChange={event => edit('width', event.target.value)} /></label><label>Количество<input aria-label={`Позиция ${index + 1}: количество`} value={draft.quantity} disabled={!enabled} onChange={event => edit('quantity', event.target.value)} /></label>
    <label>Единица цены<select aria-label={`Позиция ${index + 1}: единица цены`} value={draft.priceBasis} disabled={!enabled} onChange={event => edit('priceBasis', event.target.value)}><option value="auto">По каталогу</option><option value="per_m2">Квадратный метр</option><option value="per_sheet">Целый лист</option><option value="unit">Штука</option></select></label>
    <label>Обработка<select aria-label={`Позиция ${index + 1}: обработка`} value={draft.processing} disabled={!enabled} onChange={event => edit('processing', event.target.value)}><option value="none">Без обработки</option><option value="euro_edge">Евро-кромка</option><option value="facet">Фацет</option><option value="sandblast">Пескоструй</option></select></label>
    <label>Стороны обработки<select aria-label={`Позиция ${index + 1}: стороны`} value={draft.sides} disabled={!enabled} onChange={event => edit('sides', event.target.value)}><option value="all">Все стороны</option><option value="selected">Выбрать стороны</option></select></label>
  </div>{draft.sides === 'selected' && <div className="row wrap">{([['left', 'Слева'], ['right', 'Справа'], ['top', 'Сверху'], ['bottom', 'Снизу']] as const).map(([side, label]) => <label key={side}><input type="checkbox" checked={draft.selectedSides.includes(side)} disabled={!enabled} onChange={event => edit('selectedSides', event.target.checked ? [...draft.selectedSides, side] : draft.selectedSides.filter(value => value !== side))} />{label}</label>)}</div>}
    <label><input type="checkbox" checked={premium} disabled={!enabled} onChange={event => {setPremium(event.target.checked); setKey(newIdempotencyKey());}} /> Премиум: только материал без дефектов</label>
    {Object.values(built.errors).map((message, row) => <p key={row}>{message}</p>)}<Button busy={busy} disabled={!enabled || !built.request} onClick={save}>Сохранить уточнение позиции {index + 1}</Button>{!enabled && <p>После создания корзины изменения выполняются через её версионный процесс; здесь исходные параметры сохранены.</p>}{error != null && <ErrorState error={error} />}</div></Details>;
}
