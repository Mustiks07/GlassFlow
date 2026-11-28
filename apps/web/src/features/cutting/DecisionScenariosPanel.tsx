import {useEffect, useState} from 'react';
import {useQuery, useQueryClient} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import type {CutPlan, Dataset, Job, Part, Remnant} from '../../api/types';
import {useApi} from '../../api/context';
import {newIdempotencyKey} from '../../api/client';
import {formatAreaM2, formatDateTime, formatMoney, formatPercent} from '../../lib/format';
import {useAppStore} from '../../state/store';
import {Button, Details, ErrorState, Panel, StatusBadge, TableWrap} from '../../ui/kit';
import {JobPanel} from '../shell/JobPanel';
import {useJob} from '../shell/useJob';
import {humanActor} from '../../ui/human';

type Scenario = components['schemas']['DecisionScenario'];
type Summary = components['schemas']['DecisionScenarioSummary'];
type Strategy = NonNullable<components['schemas']['ScenarioSolveRequest']['strategies']>[number];
type Event = components['schemas']['RecoveryEvent'];
const STRATEGIES: Record<Strategy, string> = {max_area: 'Максимум площади исходных остатков', whole_orders: 'Больше целых заказов', min_changes: 'Меньше изменений согласованного плана', free_original: 'Освободить выбранные исходные куски', preserve_known_orders: 'Сохранить материал для известных заказов'};

function areaMm2(text: string): number | null {
  const match = /^(\d+)(?:[,.](\d{1,6}))?$/.exec(text.trim());
  if (!match) return null;
  const value = BigInt(match[1]) * 1_000_000n + BigInt((match[2] ?? '').padEnd(6, '0'));
  return value <= BigInt(Number.MAX_SAFE_INTEGER) ? Number(value) : null;
}

export function DecisionScenariosPanel({dataset, plan, remnants, parts}: {dataset: Dataset; plan: CutPlan; remnants: Remnant[]; parts: Part[]}) {
  const {client} = useApi(); const queries = useQueryClient(); const setActivePlan = useAppStore(state => state.setActivePlan);
  const [open, setOpen] = useState(false); const [strategies, setStrategies] = useState<Strategy[]>(['max_area', 'whole_orders', 'min_changes']);
  const [concession, setConcession] = useState('0'); const [seconds, setSeconds] = useState('10'); const [free, setFree] = useState<string[]>([]); const [protectedOrders, setProtectedOrders] = useState<string[]>([]);
  const [profile, setProfile] = useState<'actual' | 'operator_interval_lower'>('actual'); const [intervalId, setIntervalId] = useState('');
  const [jobId, setJobId] = useState<string | null>(null); const job = useJob(jobId);
  const [scenarioId, setScenarioId] = useState(''); const [candidateId, setCandidateId] = useState(''); const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false); const [error, setError] = useState<unknown>(null); const [key, setKey] = useState(newIdempotencyKey);
  const saved = useQuery({queryKey: ['decision-scenarios', dataset.dataset_id], enabled: open, queryFn: () => client.get<Summary[]>('/cutting/scenarios', {query: {dataset_id: dataset.dataset_id}})});
  const intervals = useQuery({queryKey: ['recovery-events', dataset.dataset_id], enabled: open && profile === 'operator_interval_lower', queryFn: () => client.get<Event[]>('/recovery/events', {query: {dataset_id: dataset.dataset_id}})});
  const scenario = useQuery({queryKey: ['decision-scenario', dataset.dataset_id, scenarioId], enabled: Boolean(open && scenarioId), queryFn: () => client.get<Scenario>(`/cutting/scenarios/${encodeURIComponent(scenarioId)}`, {query: {dataset_id: dataset.dataset_id}})});
  const jobScenario = job.data?.result?.scenario ?? job.data?.last_valid_result?.scenario;
  const jobScenarioId = jobScenario && typeof jobScenario === 'object' && 'scenario_id' in jobScenario && typeof jobScenario.scenario_id === 'string' ? jobScenario.scenario_id : null;
  useEffect(() => {
    if (job.data && ['completed', 'cancelled', 'interrupted', 'failed'].includes(job.data.state) && jobScenarioId) {setScenarioId(jobScenarioId); void saved.refetch();}
  }, [job.data?.state, jobScenarioId]);
  const interval = intervals.data?.find(event => event.event_id === intervalId);
  const candidate = scenario.data?.alternatives.find(alternative => alternative.candidate_id === candidateId);
  const concessionMm2 = areaMm2(concession);
  const requestValid = strategies.length > 0 && concessionMm2 != null && /^\d+$/.test(seconds) && Number(seconds) > 0 && (!strategies.includes('free_original') || free.length > 0) && (!strategies.includes('preserve_known_orders') || protectedOrders.length > 0) && (profile === 'actual' || interval?.measurement_interval);
  function changed() {setChecked(false); setKey(newIdempotencyKey());}
  async function solve() {
    if (!requestValid) return; setBusy(true); setError(null); setCandidateId('');
    try {const value = await client.post<Job>('/cutting/scenarios/solve', {dataset_id: dataset.dataset_id, base_plan_id: plan.plan_id, strategies, area_concession_mm2: concessionMm2,
      free_remnant_ids: strategies.includes('free_original') ? free : [], protected_order_ids: strategies.includes('preserve_known_orders') ? protectedOrders : [], profile,
      measurement_intervals: profile === 'operator_interval_lower' && interval?.measurement_interval ? [{remnant_id: interval.remnant_id, low: interval.measurement_interval.low, nominal: interval.dimensions, high: interval.measurement_interval.high, operator: interval.operator, note: interval.measurement_interval.operator_basis}] : [],
      locks: plan.requested_locks ?? [], config: {profile: 'quick', time_limit_seconds: Number(seconds), workers: 1, minimum_free_remnants: plan.config?.minimum_free_remnants ?? 5}}, {idempotencyKey: key}); setJobId(value.job_id); setKey(newIdempotencyKey());}
    catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  async function confirm() {
    if (!scenario.data || scenario.data.request.selection_ref || !candidate?.plan || !checked) return; setBusy(true); setError(null);
    try {const used = new Set(candidate.plan.placements.filter(placement => placement.remnant_id !== 'NEW').map(placement => placement.remnant_id));
      const value = await client.post<Scenario>(`/cutting/scenarios/${encodeURIComponent(scenario.data.scenario_id)}/confirm`, {dataset_id: dataset.dataset_id, expected_version: scenario.data.version, candidate_id: candidate.candidate_id, expected_remnant_versions: Object.fromEntries([...used].map(id => [id, scenario.data!.snapshot.remnant_versions[id]])), owner_context: 'ui:cutting-workspace'}, {idempotencyKey: key});
      queries.setQueryData(['decision-scenario', dataset.dataset_id, value.scenario_id], value); setChecked(false); setKey(newIdempotencyKey());
      if (!value.request.selection_ref) setActivePlan(dataset.dataset_id, candidate.plan.plan_id);
      await queries.invalidateQueries({queryKey: ['plans', dataset.dataset_id]}); await queries.invalidateQueries({queryKey: ['remnants', dataset.dataset_id]}); await saved.refetch();
    } catch (caught) {setError(caught); await scenario.refetch();} finally {setBusy(false);}
  }
  return <Panel title="Полные варианты решения" subtitle="Сравнение на одном сохранённом снимке. До подтверждения склад и обязательства не меняются."><details className="details" onToggle={event => setOpen(event.currentTarget.open)}><summary>Сравнить цели и выбрать рабочий вариант</summary>{open && <div className="stack">
    <label>Сохранённые сравнения<select aria-label="Сохранённые сравнения" value={scenarioId} onChange={event => {setScenarioId(event.target.value); setCandidateId(''); changed();}}><option value="">Новый расчёт</option>{saved.data?.map(value => <option key={value.scenario_id} value={value.scenario_id}>{formatDateTime(value.created_at)} · {value.profile === 'actual' ? 'Фактический снимок' : 'По нижней границе замера'} · {value.state === 'ready' ? 'Можно проверить' : value.state === 'confirmed' ? 'Применено' : 'Устарело'}</option>)}</select></label>
    <fieldset><legend>Какие варианты искать</legend>{Object.entries(STRATEGIES).map(([id, label]) => <label key={id}><input type="checkbox" checked={strategies.includes(id as Strategy)} onChange={event => {setStrategies(current => event.target.checked ? [...current, id as Strategy] : current.filter(value => value !== id)); changed();}} /> {label}</label>)}</fieldset>
    <div className="form-grid"><label>Допустимая уступка площади ради целых заказов, м²<input value={concession} onChange={event => {setConcession(event.target.value); changed();}} /></label><label>Бюджет поиска вариантов, секунд<input type="number" min="1" step="1" value={seconds} onChange={event => {setSeconds(event.target.value); changed();}} /></label></div>
    <p>Ноль означает, что уступка площади не разрешена. Текущие закрепления и чужие резервы остаются обязательными; будущий спрос не придумывается.</p>
    {strategies.includes('free_original') && <Details summary="Какие исходные куски освободить">{remnants.filter(row => row.original || row.origin === 'source').map(row => <label key={row.remnant_id}><input type="checkbox" checked={free.includes(row.remnant_id)} onChange={event => {setFree(current => event.target.checked ? [...current, row.remnant_id] : current.filter(id => id !== row.remnant_id)); changed();}} /> {row.remnant_id} · {row.location_raw}</label>)}</Details>}
    {strategies.includes('preserve_known_orders') && <Details summary="Какие известные заказы учитывать">{[...new Set(parts.map(part => part.order_id))].map(id => <label key={id}><input type="checkbox" checked={protectedOrders.includes(id)} onChange={event => {setProtectedOrders(current => event.target.checked ? [...current, id] : current.filter(value => value !== id)); changed();}} /> Заказ {id}</label>)}</Details>}
    <label>Профиль размеров<select aria-label="Профиль размеров" value={profile} onChange={event => {setProfile(event.target.value as typeof profile); changed();}}><option value="actual">Текущие фактические размеры</option><option value="operator_interval_lower">Нижняя граница подтверждённого диапазона</option></select></label>
    {profile === 'operator_interval_lower' && <label>Подтверждённый диапазон наблюдения<select aria-label="Подтверждённый диапазон наблюдения" value={intervalId} onChange={event => {setIntervalId(event.target.value); changed();}}><option value="">Выберите реальный замер</option>{intervals.data?.filter(event => event.measurement_interval && event.remnant_id).map(event => <option key={event.event_id} value={event.event_id}>{event.remnant_id} · {formatDateTime(event.created_at)} · {humanActor(event.operator)}</option>)}</select></label>}
    {profile === 'operator_interval_lower' && interval && <Details summary="Сведения о сотруднике замера для поддержки"><p>Идентификатор сотрудника: {interval.operator}</p></Details>}
    <Button busy={busy} disabled={!requestValid || (job.data && !['completed', 'failed', 'cancelled', 'interrupted'].includes(job.data.state))} onClick={solve}>Рассчитать полные варианты</Button>
    {jobId && <JobPanel jobId={jobId} title="Сравнение полных вариантов" />}
    {scenario.data && scenario.data.scenario_id === jobScenarioId && job.data && ['cancelled', 'interrupted', 'failed'].includes(job.data.state) && <p role="status">Поиск остановлен. Открыт последний сохранённый допустимый комплект; это не завершённый поиск всех целей. Перед применением перепроверьте выбранный вариант.</p>}
    {scenario.data && <><p>Профиль сравнения: {scenario.data.snapshot.profile === 'actual' ? 'текущие размеры' : 'нижняя подтверждённая граница, отдельно от номинального плана'}. Ревизия базового плана: {scenario.data.baseline.revision}. Оценка материала — не прибыль; потенциальные продажи здесь не оценивались.</p>
      {scenario.data.request.selection_ref && <p role="alert">Это сравнение относится к совместной корзине. Продолжите выбор через её пошаговый план; просмотр здесь ничего не резервирует.</p>}
      {!scenario.data.reference_is_current_feasible && scenario.data.comparison_reference && <StatusBadge tone="warn">Исторический план показан для сравнения, его текущая допустимость не подтверждена</StatusBadge>}
      <ScenarioAlternativesTable scenario={scenario.data} candidateId={candidateId || scenario.data.selected_candidate_id || ''} disabled={scenario.data.state !== 'ready'} onSelect={id => {setCandidateId(id); changed();}} />
      <label><input type="checkbox" checked={checked} onChange={event => setChecked(event.target.checked)} /> Я проверил полный вариант и подтверждаю его применение с резервом материалов</label>
      <Button variant="primary" busy={busy} disabled={!candidate?.plan || !checked || scenario.data.state !== 'ready' || Boolean(scenario.data.request.selection_ref)} onClick={confirm}>Применить выбранный вариант и зарезервировать</Button>
      {scenario.data.state === 'confirmed' && <StatusBadge tone="ok">Выбранный вариант применён</StatusBadge>}
    </>}
    {(error ?? saved.error ?? scenario.error ?? intervals.error) != null && <ErrorState error={error ?? saved.error ?? scenario.error ?? intervals.error} />}
  </div>}</details></Panel>;
}

export function ScenarioAlternativesTable({scenario, candidateId, disabled = false, group = 'global', onSelect}: {scenario: Scenario; candidateId: string; disabled?: boolean; group?: string; onSelect: (id: string) => void}) {
  return <TableWrap label="Полные альтернативы"><table><thead><tr><th>Выбрать</th><th>Цель и основание</th><th>Площадь / заказы</th><th>Материал и потребность</th><th>Изменения</th></tr></thead><tbody>{scenario.alternatives.map(alternative => <tr key={alternative.candidate_id}><td><input type="radio" name={`decision-candidate-${group}-${scenario.scenario_id}`} aria-label={`Выбрать: ${STRATEGIES[alternative.strategy]}`} checked={candidateId === alternative.candidate_id} disabled={!alternative.plan || disabled} onChange={() => onSelect(alternative.candidate_id)} /></td><td>{STRATEGIES[alternative.strategy]}<p>{alternative.explanation_ru}</p>{alternative.status === 'same_as_baseline' && <StatusBadge tone="neutral">Совпадает с базовым вариантом</StatusBadge>}{!alternative.plan && <StatusBadge tone="warn">Не найдено за бюджет, невозможность не доказана</StatusBadge>}</td><td>{alternative.plan ? <>{formatPercent(alternative.plan.metrics.coverage, 2)} · {alternative.plan.metrics.fully_covered_orders} целых заказов<p>Разница площади: {formatAreaM2(alternative.delta_covered_area_mm2 ?? 0, 6)}</p></> : 'Нет допустимого плана'}</td><td>{alternative.plan ? <>{formatMoney(alternative.plan.metrics.replacement_value_tg)}<p>Новый материал: {alternative.new_part_ids?.length ?? 0} деталей; свободных исходных кусков: {alternative.free_original_remnant_ids?.length ?? 0}</p></> : 'Не определено'}</td><td>{alternative.plan ? `${alternative.changed_part_ids?.length ?? 0} деталей` : 'Не определено'}{alternative.plan && <Details summary="Сравнение размещений">{alternative.plan.placements.map(placement => <p key={placement.part_id}>{placement.part_id}: {placement.remnant_id === 'NEW' ? 'Новый материал' : `кусок ${placement.remnant_id}`} · слева {placement.x_mm ?? '—'}, снизу {placement.y_mm ?? '—'} мм</p>)}</Details>}</td></tr>)}</tbody></table></TableWrap>;
}
