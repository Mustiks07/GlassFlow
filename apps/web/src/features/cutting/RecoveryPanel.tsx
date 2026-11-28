import {useEffect, useState} from 'react';
import {useQuery, useQueryClient} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import type {Dataset, Material, Remnant} from '../../api/types';
import {useApi} from '../../api/context';
import {newIdempotencyKey} from '../../api/client';
import {formatDateTime, formatDims} from '../../lib/format';
import {parseLength} from '../../lib/units';
import {Button, Details, ErrorState, Panel, StatusBadge, TableWrap} from '../../ui/kit';
import {humanActor} from '../../ui/human';
import {flowLabel} from '../workplace/OrderFlowPanel';
import {JobPanel} from '../shell/JobPanel';
import {ScenarioAlternativesTable} from './DecisionScenariosPanel';

type Event = components['schemas']['RecoveryEvent'];
type Kind = components['schemas']['RecoveryEventCreate']['event_kind'];
const KINDS: Record<string, string> = {measurement: 'Новый фактический замер', defect: 'Обнаружен дефект', unavailable: 'Кусок разбит или отсутствует', recheck: 'Перепроверить связи и прайс'};
const STATES: Record<string, string> = {assessed: 'Последствия проверены', needs_human: 'Нужно решение владельца резерва', repairing: 'Пересчитывается восстановление', proposed: 'Предложено восстановление', resolved: 'Проверка завершена'};
const SUBJECTS: Record<string, string> = {order_sheet: 'Лист заказа', basket: 'Корзина', reminder: 'Напоминание'};

export function RecoveryPanel({dataset, remnants, materials, planId}: {dataset: Dataset; remnants: Remnant[]; materials: Map<string, Material>; planId?: string}) {
  const {client, api} = useApi(); const queries = useQueryClient(); const query = {dataset_id: dataset.dataset_id};
  const [open, setOpen] = useState(false);
  const saved = useQuery({queryKey: ['recovery-events', dataset.dataset_id], enabled: open, queryFn: () => client.get<Event[]>('/recovery/events', {query})});
  const [kind, setKind] = useState<Kind>('measurement'); const [remnantId, setRemnantId] = useState('');
  const [length, setLength] = useState(''); const [width, setWidth] = useState('');
  const [interval, setInterval] = useState(false); const [bounds, setBounds] = useState({lowLength: '', lowWidth: '', highLength: '', highWidth: '', basis: ''});
  const [operator, setOperator] = useState(''); const [note, setNote] = useState(''); const [checked, setChecked] = useState(false);
  const [event, setEvent] = useState<Event | null>(null); const [error, setError] = useState<unknown>(null); const [busy, setBusy] = useState(false); const [key, setKey] = useState(newIdempotencyKey);
  const [repairPlanId, setRepairPlanId] = useState(''); const [repairSeconds, setRepairSeconds] = useState('5'); const [robust, setRobust] = useState(false); const [candidateId, setCandidateId] = useState(''); const [repairConfirmed, setRepairConfirmed] = useState(false);
  const [inspection, setInspection] = useState({length: '', width: '', defect: ''}); const [inspectionChecked, setInspectionChecked] = useState(false);
  const inspectedLength = parseLength(inspection.length), inspectedWidth = parseLength(inspection.width);
  const plans = useQuery({queryKey: ['plans', dataset.dataset_id], enabled: open, queryFn: () => api.listPlans(dataset.dataset_id)});
  const baseId = repairPlanId || planId || plans.data?.[0]?.plan_id || '';
  const repairStatus = useQuery({queryKey: ['recovery-event', dataset.dataset_id, event?.event_id], enabled: Boolean(open && event?.status === 'repairing'), queryFn: () => client.get<Event>(`/recovery/events/${encodeURIComponent(event!.event_id)}`, {query}), refetchInterval: current => !current.state.data || current.state.data.status === 'repairing' ? 1000 : false});
  useEffect(() => {if (repairStatus.data && repairStatus.data.event_id === event?.event_id && (repairStatus.data.version !== event.version || repairStatus.data.status !== event.status)) setEvent(repairStatus.data);}, [repairStatus.data, event?.event_id, event?.version, event?.status]);
  const scenario = useQuery({queryKey: ['decision-scenario', dataset.dataset_id, event?.scenario_id], enabled: Boolean(open && event?.scenario_id), queryFn: () => client.get<components['schemas']['DecisionScenario']>(`/cutting/scenarios/${encodeURIComponent(event!.scenario_id!)}`, {query})});
  const candidate = scenario.data?.alternatives.find(row => row.candidate_id === candidateId);
  const piece = remnants.find(row => row.remnant_id === remnantId);
  const nominal = {length: parseLength(length), width: parseLength(width)};
  const low = {length: parseLength(bounds.lowLength), width: parseLength(bounds.lowWidth)}, high = {length: parseLength(bounds.highLength), width: parseLength(bounds.highWidth)};
  const intervalValid = !interval || (low.length.ok && low.width.ok && high.length.ok && high.width.ok && nominal.length.ok && nominal.width.ok && low.length.mm <= nominal.length.mm && nominal.length.mm <= high.length.mm && low.width.mm <= nominal.width.mm && nominal.width.mm <= high.width.mm && Boolean(bounds.basis.trim()));
  const valid = operator.trim() && note.trim() && checked && (kind === 'recheck' || piece) && (kind !== 'measurement' || (nominal.length.ok && nominal.width.ok && intervalValid));
  function changed() {setChecked(false); setInspectionChecked(false); setKey(newIdempotencyKey());}
  async function observe() {
    if (!valid) return; setBusy(true); setError(null);
    try {
      const body = {dataset_id: dataset.dataset_id, event_kind: kind, operator: operator.trim(), note: note.trim(), human_confirmed: true,
        remnant_id: kind === 'recheck' ? null : piece!.remnant_id, expected_remnant_version: kind === 'recheck' ? null : piece!.version,
        dimensions: kind === 'measurement' && nominal.length.ok && nominal.width.ok ? {length_mm: nominal.length.mm, width_mm: nominal.width.mm} : null,
        measurement_interval: kind === 'measurement' && interval && low.length.ok && low.width.ok && high.length.ok && high.width.ok ? {low: {length_mm: low.length.mm, width_mm: low.width.mm}, high: {length_mm: high.length.mm, width_mm: high.width.mm}, operator_basis: bounds.basis.trim()} : null};
      setEvent(await client.post<Event>('/recovery/events', body, {idempotencyKey: key})); setChecked(false); setKey(newIdempotencyKey());
      await queries.invalidateQueries({queryKey: ['remnants', dataset.dataset_id]}); await saved.refetch();
    } catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  async function resolve() {
    const current = remnants.find(row => row.remnant_id === event?.remnant_id);
    if (!event || !current || !checked || !operator.trim() || !note.trim()) return; setBusy(true); setError(null);
    try {setEvent(await client.post<Event>(`/recovery/events/${encodeURIComponent(event.event_id)}/resolve-hold`, {dataset_id: dataset.dataset_id, expected_version: event.version, expected_remnant_version: current.version, operator: operator.trim(), note: note.trim(), human_confirmed: true}, {idempotencyKey: key})); setChecked(false); setKey(newIdempotencyKey()); await saved.refetch(); await queries.invalidateQueries({queryKey: ['remnants', dataset.dataset_id]});}
    catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  async function inspectRetract() {
    const current = remnants.find(row => row.remnant_id === event?.remnant_id);
    if (!event || !current || !event.physical_reconciliation_required || !inspectionChecked || !inspectedLength.ok || !inspectedWidth.ok || !inspection.defect || !operator.trim() || !note.trim()) return;
    setBusy(true); setError(null);
    try {setEvent(await client.post<Event>(`/recovery/events/${encodeURIComponent(event.event_id)}/inspect-retract`, {dataset_id: dataset.dataset_id, expected_version: event.version, expected_remnant_version: current.version, operator: operator.trim(), note: note.trim(), human_confirmed: true, observation_retracted: true, confirmed_dimensions: {length_mm: inspectedLength.mm, width_mm: inspectedWidth.mm}, confirmed_defect: inspection.defect === 'yes'}, {idempotencyKey: key})); setInspectionChecked(false); setChecked(false); setKey(newIdempotencyKey()); await queries.invalidateQueries({predicate: item => item.queryKey.includes(dataset.dataset_id)});}
    catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  async function repair() {
    if (!event || !baseId || !operator.trim() || !note.trim() || !checked) return; setBusy(true); setError(null);
    try {setEvent(await client.post<Event>(`/recovery/events/${encodeURIComponent(event.event_id)}/solve`, {dataset_id: dataset.dataset_id, expected_version: event.version, operator: operator.trim(), note: note.trim(), human_confirmed: true,
      scenario: {dataset_id: dataset.dataset_id, base_plan_id: baseId, strategies: ['max_area', 'whole_orders', 'min_changes'], area_concession_mm2: 0,
        profile: robust && event.measurement_interval ? 'operator_interval_lower' : 'actual', measurement_intervals: robust && event.measurement_interval ? [{remnant_id: event.remnant_id, low: event.measurement_interval.low, nominal: event.dimensions, high: event.measurement_interval.high, operator: event.operator, note: event.measurement_interval.operator_basis}] : [],
        config: {profile: 'quick', time_limit_seconds: Number(repairSeconds), workers: 1, minimum_free_remnants: 5}}}, {idempotencyKey: key})); setCandidateId(''); setRepairConfirmed(false); setChecked(false); setKey(newIdempotencyKey()); await saved.refetch();}
    catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  async function confirmRepair() {
    if (!event || !scenario.data || !candidate?.plan || !repairConfirmed || !operator.trim() || !note.trim()) return; setBusy(true); setError(null);
    try {const used = new Set(candidate.plan.placements.filter(placement => placement.remnant_id !== 'NEW').map(placement => placement.remnant_id));
      setEvent(await client.post<Event>(`/recovery/events/${encodeURIComponent(event.event_id)}/confirm`, {dataset_id: dataset.dataset_id, expected_version: event.version, operator: operator.trim(), note: note.trim(), human_confirmed: true,
        scenario_id: scenario.data.scenario_id, scenario_version: scenario.data.version, candidate_id: candidate.candidate_id,
        expected_remnant_versions: Object.fromEntries([...used].map(id => [id, scenario.data!.snapshot.remnant_versions[id]])), owner_context: 'ui:cutting-workspace'}, {idempotencyKey: key}));
      setRepairConfirmed(false); setKey(newIdempotencyKey()); await queries.invalidateQueries({predicate: item => item.queryKey.includes(dataset.dataset_id)});
    } catch (caught) {setError(caught); await scenario.refetch();} finally {setBusy(false);}
  }
  return <Panel title="Изменения и восстановление" subtitle="Фактическое наблюдение → последствия для обязательств → проверяемое решение. История выполненного не переписывается."><details className="details" onToggle={change => setOpen(change.currentTarget.open)}><summary>Зарегистрировать изменение и проверить связанные действия</summary>{open && <div className="stack">
    <label>Сохранённые изменения<select aria-label="Сохранённые изменения" value={event?.event_id ?? ''} onChange={change => {setEvent(saved.data?.find(row => row.event_id === change.target.value) ?? null); changed();}}><option value="">Новое наблюдение</option>{saved.data?.map(row => <option key={row.event_id} value={row.event_id}>{formatDateTime(row.created_at)} · {KINDS[row.event_kind]}{row.remnant_id ? ` · ${row.remnant_id}` : ''}</option>)}</select></label>
    <label>Что произошло<select aria-label="Что произошло" value={kind} onChange={change => {setKind(change.target.value as Kind); setEvent(null); changed();}}>{Object.entries(KINDS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
    {kind !== 'recheck' && <label>Наблюдаемый кусок<select aria-label="Наблюдаемый кусок" value={remnantId} onChange={change => {setRemnantId(change.target.value); setEvent(null); changed();}}><option value="">Выберите кусок</option>{remnants.filter(row => row.status !== 'consumed').map(row => <option key={row.remnant_id} value={row.remnant_id}>{row.remnant_id} · {materials.get(row.material_id)?.name ?? 'Материал без названия'} · {formatDims(row.dimensions)} · {row.location_raw}</option>)}</select></label>}
    {kind === 'measurement' && <><div className="form-grid"><label>Новая фактическая длина<input value={length} onChange={change => {setLength(change.target.value); changed();}} /></label><label>Новая фактическая ширина<input value={width} onChange={change => {setWidth(change.target.value); changed();}} /></label></div><label><input type="checkbox" checked={interval} onChange={change => {setInterval(change.target.checked); changed();}} /> Указать подтверждённый диапазон замера</label>{interval && <div className="stack"><p>Диапазон задаёт сотрудник на основании замера. Он не является вероятностью брака.</p><div className="form-grid">{([['lowLength', 'Минимальная длина'], ['lowWidth', 'Минимальная ширина'], ['highLength', 'Максимальная длина'], ['highWidth', 'Максимальная ширина']] as const).map(([field, label]) => <label key={field}>{label}<input value={bounds[field]} onChange={change => {setBounds(current => ({...current, [field]: change.target.value})); changed();}} /></label>)}</div><label>Основание диапазона<textarea value={bounds.basis} onChange={change => {setBounds(current => ({...current, basis: change.target.value})); changed();}} /></label>{!intervalValid && <p role="alert">Укажите обе границы, включающие фактический замер, и основание диапазона.</p>}</div>}</>}
    <label>Сотрудник, подтвердивший наблюдение<input aria-label="Сотрудник, подтвердивший наблюдение" value={operator} onChange={change => {setOperator(change.target.value); changed();}} /></label><label>Основание наблюдения или решения<textarea aria-label="Основание наблюдения или решения" value={note} onChange={change => {setNote(change.target.value); changed();}} /></label>
    <p>Применимое изменение будет записано в склад. Чужие резервы не снимаются автоматически, а подтверждённый физический расход не отменяется.</p>
    <label><input type="checkbox" checked={checked} onChange={change => setChecked(change.target.checked)} /> Я проверил введённые сведения и подтверждаю выбранное действие</label>
    <Button busy={busy} disabled={!valid} onClick={observe}>Зафиксировать наблюдение и проверить связи</Button>
    {event && <section className="stack" aria-label="Последствия изменения"><StatusBadge tone={event.hold_active ? 'warn' : 'info'}>{STATES[event.status]}</StatusBadge><p>Наблюдение сохранил: {humanActor(event.operator)}.</p><Details summary="Сведения о сотруднике наблюдения для поддержки"><p>Идентификатор сотрудника: {event.operator}</p></Details>{event.dimensions && <p>Размеры в сохранённом наблюдении: {formatDims(event.dimensions)}. Их регистрация ещё не подтверждает изменение склада.</p>}<p>{event.observation_retracted ? 'Ложное наблюдение отозвано после осмотра. Сохранённые факты и выполненные операции не переписаны.' : event.domain_change_applied ? 'Изменение применено к рабочему складу.' : 'Изменение не применено: сначала требуется решение по действующим обязательствам.'}</p>{event.notes.map((message, index) => <p key={index}>{message}</p>)}
      <TableWrap label="Связанные обязательства"><table><thead><tr><th>Запись</th><th>До</th><th>После</th><th>Следующее действие</th></tr></thead><tbody>{event.dependencies.map(dependency => <tr key={`${dependency.subject_type}:${dependency.subject_id}`}><td>{SUBJECTS[dependency.subject_type] ?? 'Связанная запись'}<Details summary="Номер записи для поддержки">{dependency.subject_id}</Details></td><td>{flowLabel(dependency.state_before)}</td><td>{flowLabel(dependency.state_after)}</td><td>{dependency.action_needed}{dependency.immutable && <StatusBadge tone="neutral">Выполненная история сохранена</StatusBadge>}</td></tr>)}</tbody></table></TableWrap>
      {event.hold_active && !event.physical_reconciliation_required && <><p>Кусок заблокирован для новых выдач. Владелец должен решить судьбу своего резерва; после его явного освобождения можно применить наблюдение.</p><Button busy={busy} disabled={!checked || !operator.trim() || !note.trim()} onClick={resolve}>Применить наблюдение после освобождения резерва</Button></>}
      {event.hold_active && event.physical_reconciliation_required && <section className="stack" aria-label="Повторный осмотр начатого исполнения"><p role="alert">По этому куску уже подтверждены физические операции. Новое наблюдение сохранено, но размеры и выполненные резы не переписаны. Обычное снятие резерва или новый раскрой не отменяет эту блокировку.</p><p>Если первоначальное наблюдение оказалось ошибкой, повторно осмотрите материал и сохранённую программу. Введите проверенные факты заново. Если размеры или дефект действительно изменились, блокировка останется до отдельного решения ответственного по оставшимся участкам.</p><div className="form-grid"><label>Проверенная длина, мм<input aria-label="Повторный осмотр: длина" value={inspection.length} onChange={change => {setInspection(current => ({...current, length: change.target.value})); setInspectionChecked(false); changed();}} /></label><label>Проверенная ширина, мм<input aria-label="Повторный осмотр: ширина" value={inspection.width} onChange={change => {setInspection(current => ({...current, width: change.target.value})); setInspectionChecked(false); changed();}} /></label><label>Результат проверки дефектов<select aria-label="Повторный осмотр: дефекты" value={inspection.defect} onChange={change => {setInspection(current => ({...current, defect: change.target.value})); setInspectionChecked(false); changed();}}><option value="">Выберите результат осмотра</option><option value="no">Дефектов нет</option><option value="yes">Дефект есть</option></select></label></div><label><input type="checkbox" checked={inspectionChecked} onChange={change => setInspectionChecked(change.target.checked)} /> Я повторно осмотрел материал и программу; исходное наблюдение было ошибочным</label><Button busy={busy} disabled={!inspectionChecked || !inspectedLength.ok || !inspectedWidth.ok || !inspection.defect || !operator.trim() || !note.trim()} onClick={inspectRetract}>Подтвердить повторный осмотр и отозвать ложное наблюдение</Button></section>}
      <p>Регистрация последствий сама по себе не является найденным восстановлением. Новый план нужно рассчитать, сравнить и подтвердить отдельно.</p>
      <label>План для восстановления<select aria-label="План для восстановления" value={baseId} onChange={change => {setRepairPlanId(change.target.value); changed();}}><option value="">Выберите исходный план</option>{plans.data?.map((plan, index) => <option key={plan.plan_id} value={plan.plan_id}>План {index + 1} · ревизия {plan.revision}</option>)}</select></label>
      <label>Бюджет восстановления, секунд<input type="number" min="1" step="1" value={repairSeconds} onChange={change => {setRepairSeconds(change.target.value); changed();}} /></label>
      {event.measurement_interval && <label><input type="checkbox" checked={robust} onChange={change => {setRobust(change.target.checked); changed();}} /> Искать отдельно по нижней подтверждённой границе замера</label>}
      <Button busy={busy} disabled={!baseId || !checked || !operator.trim() || !note.trim() || !/^\d+$/.test(repairSeconds) || Number(repairSeconds) < 1 || event.status === 'repairing' || event.status === 'resolved' || event.physical_reconciliation_required} onClick={repair}>Рассчитать варианты восстановления</Button>
      {event.repair_job_id && <JobPanel jobId={event.repair_job_id} title="Восстановление после изменения" />}
      {scenario.data && <><p>Профиль: {scenario.data.snapshot.profile === 'actual' ? 'фактические размеры' : 'нижняя подтверждённая граница'}. Оценка материала не является прибылью; потенциальные продажи не включены.</p><ScenarioAlternativesTable scenario={scenario.data} candidateId={candidateId || event.selected_candidate_id || ''} group="recovery" disabled={event.status !== 'proposed' || scenario.data.state !== 'ready'} onSelect={id => {setCandidateId(id); setRepairConfirmed(false); setKey(newIdempotencyKey());}} />
        <label><input type="checkbox" checked={repairConfirmed} onChange={change => setRepairConfirmed(change.target.checked)} /> Я проверил полный вариант восстановления и подтверждаю его применение с резервом</label>
        <Button variant="primary" busy={busy} disabled={!candidate?.plan || !repairConfirmed || !operator.trim() || !note.trim() || event.status !== 'proposed'} onClick={confirmRepair}>Применить выбранное восстановление</Button>
      </>}
      {event.status === 'resolved' && <StatusBadge tone="ok">{event.observation_retracted ? 'Повторный осмотр подтверждён; можно продолжить сохранённое исполнение' : 'Восстановление применено; выполненная история сохранена'}</StatusBadge>}
    </section>}
    {(error ?? saved.error ?? repairStatus.error ?? scenario.error ?? plans.error) != null && <ErrorState error={error ?? saved.error ?? repairStatus.error ?? scenario.error ?? plans.error} />}
  </div>}</details></Panel>;
}
