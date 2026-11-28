import { OrderJournal } from './OrderJournal';
import { useCallback, useEffect, useState } from 'react';
import { OperationalDocument } from './OperationalDocument';
import { useQuery } from '@tanstack/react-query';
import type { components } from '../../../../../packages/contracts/schema';
import { useApi } from '../../api/context';
import { newIdempotencyKey } from '../../api/client';
import type { Dataset, Quote } from '../../api/types';
import { Button, Details, ErrorState, Panel } from '../../ui/kit';
import { formatMoney } from '../../lib/format';
import { useRoute } from '../../state/router';
import { OrderProgress } from '../../ui/OrderProgress';
import { humanText } from '../../ui/human';
import {ExecutionHistory, useExecutionSummaries, type ExecutionDetail, type ExecutionRef} from './ExecutionHistory';
import {ProductionExecutionPanel} from './ProductionExecutionPanel';
import {MaterialUseReceiptSummary} from './MaterialUseReceiptSummary';

type Sheet = components['schemas']['OrderSheet'];
type Part = components['schemas']['Part'];
type Placement = components['schemas']['Placement'];
export const flowLabel = (state?: string) => ({ draft: 'Черновик', needs_review: 'Нужно уточнение',
  ready: 'Проверено', confirmed: 'Подтверждено', reserved: 'В резерве', checked: 'Склад проверен',
  handed_over: 'Передано в работу', completed: 'Расход подтвержден', stale: 'Нужна перепроверка',
  cancelled: 'Отменено', open: 'Открыт', missing: 'Нет расчета', unchecked: 'Не проверен',
  partial: 'Подтверждена часть операций', proposed: 'Предложено', needs_human: 'Нужно решение ответственного',
} as Record<string, string>)[state ?? ''] ?? 'Состояние не определено';

export function ActualUse({ dataset, subject, kind, onDone }: {
  dataset: Dataset; subject: { version?: number; order_id?: string; basket_id?: string };
  kind: 'order' | 'basket'; onDone: () => void;
}) {
  const { client } = useApi();
  const [template, setTemplate] = useState<{ parts: Part[]; placements: Placement[] } | null>(null);
  const [reservedParents, setReservedParents] = useState<string[]>([]);
  const [checked, setChecked] = useState(false);
  const [note, setNote] = useState('');
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [key, setKey] = useState(newIdempotencyKey);
  const [execution, setExecution] = useState<ExecutionRef | null>(null);
  const [assessment, setAssessment] = useState<components['schemas']['MaterialUseAssessment'] | null>(null);
  const [returnChecked, setReturnChecked] = useState(false);
  const [production, setProduction] = useState(false); const [productionAttached, setProductionAttached] = useState(false); const [productionReady, setProductionReady] = useState(false); const [physicalStarted, setPhysicalStarted] = useState(false); const [operator, setOperator] = useState('');
  const subjectId = subject.order_id ?? subject.basket_id ?? '';
  const history = useExecutionSummaries(dataset.dataset_id, kind, subjectId);
  const started = history.data?.find(value => value.state === 'in_progress' || value.state === 'ready_for_confirmation');
  const locked = physicalStarted || Boolean(started);
  const body = { dataset_id: dataset.dataset_id, subject_type: kind, subject_id: subject.order_id ?? subject.basket_id,
    expected_version: subject.version, execution_ref: 'new', execution_version: 1,
    operator: operator.trim() || 'local-manager', note, discrepancy_reason: note };
  const updateProgress = useCallback((complete: boolean, physicallyStarted: boolean) => {setProductionReady(complete); setPhysicalStarted(physicallyStarted);}, []);
  function geometryChanged() {setExecution(null); setAssessment(null); setReturnChecked(false); setChecked(false); setProductionReady(false); setProductionAttached(false); setKey(newIdempotencyKey());}
  function resume(value: ExecutionDetail) {setTemplate({parts: value.parts, placements: value.actual_plan.placements}); setReservedParents(Object.keys(value.scope.remnant_versions)); setExecution({execution_ref: value.summary.execution_ref, execution_version: value.summary.execution_version}); setOperator(value.summary.operator); setProduction(value.summary.production_recorded); setProductionAttached(value.summary.production_recorded); setPhysicalStarted(Object.values(value.summary.progress?.completed_operations ?? {}).some(count => count > 0)); setProductionReady(value.summary.progress?.complete ?? false); setAssessment(null); setReturnChecked(false); setChecked(false); setKey(newIdempotencyKey());}
  const unusedPieces = useQuery({queryKey: ['unused-return-pieces', dataset.dataset_id, assessment?.unused_remnant_ids], enabled: Boolean(assessment?.unused_remnant_ids?.length), queryFn: () => Promise.all((assessment?.unused_remnant_ids ?? []).map(id => apiPiece(id)))});
  function apiPiece(id: string) {return client.get<components['schemas']['Remnant']>(`/remnants/${encodeURIComponent(id)}`, {query: {dataset_id: dataset.dataset_id}});}
  const reservedPieces = useQuery({queryKey: ['execution-reserved-pieces', dataset.dataset_id, reservedParents], enabled: Boolean(reservedParents.length), queryFn: () => Promise.all(reservedParents.map(apiPiece))});
  async function prepare() {
    if (locked) return;
    setBusy(true); setError(null);
    try { const value = await client.post<{ parts: Part[]; placements: Placement[] }>('/cutting/execution-template', body);
      setTemplate({ parts: value.parts, placements: value.placements }); setReservedParents([...new Set(value.placements.filter(placement => placement.remnant_id !== 'NEW').map(placement => placement.remnant_id))]); geometryChanged(); }
    catch (e) { setError(e); } finally { setBusy(false); }
  }
  async function recordExecution(recordedBy: string, reason: string): Promise<ExecutionRef> {
    if (!template) throw new Error('Сначала проверьте фактические детали.');
    const value = await client.post<ExecutionRef>('/cutting/executions', {...body, ...template, operator: recordedBy, note: reason, discrepancy_reason: reason}, {idempotencyKey: `${key}:execution`});
    const ref = {execution_ref: value.execution_ref, execution_version: value.execution_version}; setExecution(ref); setOperator(recordedBy); setChecked(false); return ref;
  }
  async function adoptProduction(ref: ExecutionRef) {setExecution({execution_ref: ref.execution_ref, execution_version: ref.execution_version}); setProductionAttached(true); setAssessment(null); setReturnChecked(false); setChecked(false); setKey(newIdempotencyKey());
    try {const value = await client.get<ExecutionDetail>(`/cutting/executions/${encodeURIComponent(ref.execution_ref)}`, {query: {dataset_id: dataset.dataset_id}}); setOperator(value.summary.operator);} catch (caught) {setError(caught);}
  }
  async function review() {
    if (!template || (production && !productionReady)) return; setBusy(true); setError(null); setAssessment(null); setReturnChecked(false); setChecked(false);
    try {const ref = execution ?? await recordExecution(body.operator, note); setAssessment(await client.post<components['schemas']['MaterialUseAssessment']>('/material-use/preview', {...body, ...ref}));}
    catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  const returnsReady = !assessment?.unused_remnant_ids?.length || (returnChecked && unusedPieces.data?.length === assessment.unused_remnant_ids.length);
  async function confirm() {
    if (!template || !assessment || !returnsReady || !checked || !note.trim() || (production && (!productionReady || !operator.trim()))) return;
    setBusy(true); setError(null);
    try {
      const recorded = execution ?? await recordExecution(body.operator, note);
      const ref = { execution_ref: recorded.execution_ref, execution_version: recorded.execution_version };
      setExecution(ref);
      await client.post('/material-use', { ...body, ...ref, return_untouched_remnants: assessment.unused_remnant_ids ?? [], untouched_return_confirmed: Boolean(assessment.unused_remnant_ids?.length && returnChecked) }, { idempotencyKey: `${key}:use` });
      onDone();
    } catch (e) { setError(e); } finally { setBusy(false); }
  }
  return <section className="stack" aria-label="Фактическое исполнение">
    <ExecutionHistory datasetId={dataset.dataset_id} kind={kind} subjectId={subjectId} onResume={resume} />
    {locked && <p role="alert">Есть подтверждённые физические операции. Геометрию нельзя заменить; откройте сохранённое исполнение и продолжите его.</p>}
    <Button onClick={prepare} busy={busy} disabled={locked}>Проверить фактическое исполнение</Button>
    {template && <>
      <p className="small">Показано плановое размещение. Сверьте каждую деталь с фактическим результатом и исправьте размеры при расхождении.</p>
      {template.parts.map((part, index) => <div className="row wrap" key={part.part_id}>
        <span>Деталь {index + 1}<Details summary="Номера детали и материала для поддержки">{part.part_id} · {part.material_id}</Details></span>
        <label>Фактическая длина, мм <input type="number" min="1" disabled={locked} value={part.dimensions.length_mm} onChange={e => {
          const parts = structuredClone(template.parts); parts[index].dimensions.length_mm = Number(e.target.value);
          setTemplate({ ...template, parts }); geometryChanged();
        }} /></label>
        <label>Фактическая ширина, мм <input type="number" min="1" disabled={locked} value={part.dimensions.width_mm} onChange={e => {
          const parts = structuredClone(template.parts); parts[index].dimensions.width_mm = Number(e.target.value);
          setTemplate({ ...template, parts }); geometryChanged();
        }} /></label>
        <span>{template.placements[index]?.remnant_id === 'NEW' ? 'Новый материал' : `Кусок ${template.placements[index]?.remnant_id ?? 'не указан'}`} · отступ слева {template.placements[index]?.x_mm ?? 'не задан'} мм, снизу {template.placements[index]?.y_mm ?? 'не задан'} мм</span>
        {template.placements[index] && <Details summary={`Уточнить фактическое размещение детали ${index + 1}`}><div className="form-grid"><label>Фактический кусок<select aria-label={`Деталь ${index + 1}: фактический кусок`} disabled={locked} value={template.placements[index].remnant_id} onChange={event => {const placements = structuredClone(template.placements); placements[index].remnant_id = event.target.value; setTemplate({...template, placements}); geometryChanged();}}>{reservedPieces.data?.map(piece => <option key={piece.remnant_id} value={piece.remnant_id}>{piece.remnant_id} · {piece.dimensions.length_mm}×{piece.dimensions.width_mm} мм · {piece.location_raw}</option>)}{template.placements[index].remnant_id === 'NEW' && <option value="NEW">Новый материал</option>}</select></label>{(['x_mm', 'y_mm'] as const).map(axis => <label key={axis}>{axis === 'x_mm' ? 'Отступ слева, мм' : 'Отступ снизу, мм'}<input aria-label={`Деталь ${index + 1}: ${axis === 'x_mm' ? 'слева' : 'снизу'}`} type="number" min="0" step="1" disabled={locked} value={template.placements[index][axis] ?? ''} onChange={event => {const placements = structuredClone(template.placements); placements[index][axis] = Number(event.target.value); setTemplate({...template, placements}); geometryChanged();}} /></label>)}<label><input type="checkbox" aria-label={`Деталь ${index + 1}: поворот`} disabled={locked} checked={template.placements[index].rot === 1} onChange={event => {const placements = structuredClone(template.placements); placements[index].rot = event.target.checked ? 1 : 0; setTemplate({...template, placements}); geometryChanged();}} /> Поворот на 90°</label></div></Details>}
      </div>)}
      <label><input type="checkbox" checked={production} disabled={locked || productionAttached} onChange={event => {setProduction(event.target.checked); setChecked(false);}} /> Проверить производственную программу и учитывать выходы исполнения</label>
      {production && <ProductionExecutionPanel key={JSON.stringify([template.parts.map(part => [part.part_id, part.dimensions]), template.placements])} datasetId={dataset.dataset_id} reference={execution} parentIds={[...new Set(template.placements.filter(placement => placement.remnant_id !== 'NEW').map(placement => placement.remnant_id))]} prepare={recordExecution} onReference={ref => void adoptProduction(ref)} onProgress={updateProgress} />}
      {production && <label>Кто подтверждает фактический расход<input aria-label="Подтверждающий фактический расход" value={operator} onChange={event => {setOperator(event.target.value); setChecked(false); setKey(newIdempotencyKey());}} /></label>}
      <label>Результат проверки / причина расхождения <input value={note} onChange={e => {setNote(e.target.value); setChecked(false); setKey(newIdempotencyKey());}} /></label>
      <Button busy={busy} disabled={!note.trim() || (production && !productionReady)} onClick={review}>Проверить последствия фактического расхода</Button>
      {assessment && <><p>Фактическая геометрия проверена. Плановая оценка материала: {formatMoney(assessment.planned_material_value_tg)}; фактическая: {formatMoney(assessment.actual_material_value_tg)}. Это оценка материала, не выручка.</p>
        {Boolean(assessment.requested_geometry_difference_part_ids?.length) && <p role="alert">Размеры отличаются от запрошенных у деталей: {assessment.requested_geometry_difference_part_ids!.map(id => `№${(template.parts.findIndex(part => part.part_id === id) + 1) || '—'}`).join(', ')}. Причина обязательна даже при одинаковой площади.</p>}
        {Boolean(assessment.unused_remnant_ids?.length) && <section className="stack"><p role="alert">Эти зарезервированные куски отсутствуют в фактическом исполнении. Система не будет молча списывать или возвращать их. Сверьте каждый кусок, место и отсутствие обработки.</p>{unusedPieces.data?.map(piece => <p key={piece.remnant_id}>Кусок {piece.remnant_id} · {piece.dimensions.length_mm}×{piece.dimensions.width_mm} мм · {piece.location_raw}</p>)}<label><input type="checkbox" checked={returnChecked} disabled={!unusedPieces.data} onChange={event => {setReturnChecked(event.target.checked); setChecked(false); setKey(newIdempotencyKey());}} /> Проверены, не обрабатывались; вернуть на склад</label>{unusedPieces.error != null && <ErrorState error={unusedPieces.error} />}</section>}
      </>}
      <label><input type="checkbox" checked={checked} onChange={e => setChecked(e.target.checked)} /> Я сверил фактические детали и подтверждаю расход материала</label>
      <Button variant="primary" busy={busy} disabled={!assessment || !returnsReady || !checked || !note.trim() || (production && (!productionReady || !operator.trim())) || Boolean(started && execution?.execution_ref !== started.execution_ref)} onClick={confirm}>Подтвердить фактический расход один раз</Button>
    </>}
    {error != null && <ErrorState error={error} />}
  </section>;
}

export function OrderFlowPanel({ dataset, quote }: { dataset: Dataset; quote: Quote | null }) {
  const { client } = useApi();
  const targetId = useRoute().params.get('order_id');
  const [selected, setSelected] = useState<Sheet | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  const [remnant, setRemnant] = useState('');
  const [retryKey, setRetryKey] = useState(newIdempotencyKey);
  const list = useQuery({ queryKey: ['order-sheets', dataset.dataset_id],
    queryFn: () => client.get<Sheet[]>('/order-sheets', { query: { dataset_id: dataset.dataset_id } }) });
  useEffect(() => {
    let current = true;
    if (targetId) client.get<Sheet>(`/order-sheets/${encodeURIComponent(targetId)}`, { query: { dataset_id: dataset.dataset_id } })
      .then(value => { if (current) { setSelected(value); setRemnant(value.facts?.remnant.remnant_id ?? ''); setError(null); } })
      .catch(e => { if (current) setError(e); });
    return () => { current = false; };
  }, [client, dataset.dataset_id, targetId]);
  async function create() {
    if (!quote?.customer_id) return;
    setBusy(true); setError(null);
    try {
      const sheet = await client.post<Sheet>('/order-sheets', { dataset_id: dataset.dataset_id,
        customer_ref: quote.customer_id, request_text: quote.product_name ?? 'Заявка из расчета' }, { idempotencyKey: retryKey });
      setSelected(sheet); setRemnant(quote.candidate_refs?.[0]?.remnant_id ?? '');
      setRetryKey(newIdempotencyKey()); await list.refetch();
    } catch (e) { setError(e); } finally { setBusy(false); }
  }
  async function command(operation: string) {
    if (!selected) return;
    setBusy(true); setError(null);
    try {
      let extra = {};
      if (operation === 'bind' && quote) {
        const piece = await client.get<{ version: number }>(`/remnants/${encodeURIComponent(remnant)}`, { query: { dataset_id: dataset.dataset_id } });
        extra = { quote_id: quote.quote_id, quote_revision: quote.revision, remnant_id: remnant, remnant_version: piece.version };
      }
      const result = await client.post<Sheet>(`/order-sheets/${selected.order_id}/${operation}`,
        { dataset_id: dataset.dataset_id, expected_version: selected.version, operator: 'local-manager', note, ...extra },
        { idempotencyKey: `${retryKey}:${operation}` });
      setSelected(result); setRetryKey(newIdempotencyKey()); await list.refetch();
    } catch (e) { setError(e); await list.refetch(); } finally { setBusy(false); }
  }
  return <Panel title="Предложение и задание складу" subtitle="Подтверждение, резерв, личная проверка, передача и фактический расход — отдельные действия.">
    <div className="stack">
      {dataset.mode !== 'workspace' ? <p>Откройте рабочую копию для операций заказа.</p> : <>
        <Button variant={selected?'secondary':'primary'} onClick={create} busy={busy} disabled={!quote?.customer_id || quote.status !== 'confirmed'}>Создать лист из подтвержденного расчета</Button>
        {!quote?.customer_id && <p className="small muted">Сначала укажите заказчика в расчете. Анонимный расчет не назначается клиенту автоматически.</p>}
        <label>Сохраненные заказы <select value={selected?.order_id ?? ''} onChange={e => setSelected(list.data?.find(s => s.order_id === e.target.value) ?? null)}>
          <option value="">Выберите заказ</option>{list.data?.map(s => <option key={s.order_id} value={s.order_id}>{s.customer_ref} · {flowLabel(s.quote_state)} · {flowLabel(s.lifecycle)}</option>)}
        </select></label>
      </>}
      {selected && <>
        <OrderProgress state={selected.lifecycle==='completed'?'completed':selected.lifecycle==='cancelled'?'cancelled':selected.lifecycle==='handed_over'?'handed_over':selected.warehouse_state==='checked'?'checked':selected.reservation?.state==='active'?'reserved':selected.quote_state==='confirmed'?'confirmed':'draft'} />
        <p>Клиент: {selected.customer_ref} · версия {selected.version} · {flowLabel(selected.quote_state)} / {flowLabel(selected.warehouse_state)} / {flowLabel(selected.lifecycle)}</p>
        {selected.stale_reason && <><p role="alert">{humanText(selected.stale_reason, 'Данные заказа изменились. Обновите расчёт и повторно проверьте кусок перед резервом.')}</p><Details summary="Причина изменения для поддержки">{selected.stale_reason}</Details></>}
        {selected.offer && <div className="metric"><span>Предложение клиенту</span><strong>{formatMoney(selected.offer.quote.total_tg)}</strong><span>{selected.offer.quote.product_name}</span></div>}
        {selected.warehouse_task && <div><strong>Задание складу</strong><p>{selected.warehouse_task.remnant.remnant_id} · {selected.warehouse_task.remnant.location_raw} · {selected.warehouse_task.requested_dimensions.length_mm}×{selected.warehouse_task.requested_dimensions.width_mm} мм · {selected.warehouse_task.quantity} шт.</p></div>}
        {selected.lifecycle === 'open' && <>
          <label>Кусок для нового расчета <input value={remnant} onChange={e => setRemnant(e.target.value)} /></label>
          <Button onClick={() => command('bind')} busy={busy} disabled={!quote || !remnant || quote.status !== 'confirmed'}>Привязать текущий расчет и кусок</Button>
          <label>Заметка личной проверки <input value={note} onChange={e => setNote(e.target.value)} /></label>
          <div className="row wrap">
            <Button onClick={() => command('confirm')} busy={busy} disabled={selected.quote_state !== 'draft'}>Подтвердить предложение</Button>
            <Button onClick={() => command('reserve')} busy={busy} disabled={selected.quote_state !== 'confirmed' || selected.reservation?.state === 'active'}>Резерв для заказа</Button>
            <Button onClick={() => command('warehouse-check')} busy={busy} disabled={!note.trim() || selected.reservation?.state !== 'active'}>Склад проверен лично</Button>
            <Button onClick={() => command('handover')} busy={busy} disabled={selected.warehouse_state !== 'checked'}>Передать в работу</Button>
            <Button onClick={() => command('release')} busy={busy} disabled={selected.reservation?.state !== 'active'}>Снять резерв заказа</Button>
            <Button onClick={() => command('cancel')} busy={busy}>Отменить заказ</Button>
          </div>
        </>}
        {selected.lifecycle === 'handed_over' && <ActualUse key={`${dataset.dataset_id}:${selected.order_id}`} dataset={dataset} subject={selected} kind="order" onDone={async () => {
          setSelected(await client.get<Sheet>(`/order-sheets/${selected.order_id}`, { query: { dataset_id: dataset.dataset_id } })); await list.refetch();
        }} />}
        <OrderJournal datasetId={dataset.dataset_id} id={selected.order_id} version={selected.version??0} kind="order" />
        {selected.material_use_id && <><p role="status">Фактический расход записан. Повторного списания нет.</p><MaterialUseReceiptSummary datasetId={dataset.dataset_id} usageId={selected.material_use_id} /><Details summary="Запись расхода для поддержки">{selected.material_use_id}</Details></>}
        {selected.lifecycle === 'completed' && <ExecutionHistory datasetId={dataset.dataset_id} kind="order" subjectId={selected.order_id} />}
        {dataset.mode === 'workspace' && selected.quote_state === 'confirmed' && selected.lifecycle !== 'completed' && selected.lifecycle !== 'cancelled' && selected.version != null && <OperationalDocument datasetId={dataset.dataset_id} kind="order" subjectId={selected.order_id} version={selected.version} />}
      </>}
      {error != null && <ErrorState error={error} />}
    </div>
  </Panel>;
}
