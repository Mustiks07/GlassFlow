import {useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import {useApi} from '../../api/context';
import {newIdempotencyKey} from '../../api/client';
import type {Dataset} from '../../api/types';
import {Button, Details, ErrorState, Panel, StatusBadge} from '../../ui/kit';
import {formatDateTime, formatMoney} from '../../lib/format';

type Projection = components['schemas']['EconomicProjection'];
type Assumptions = components['schemas']['EconomicAssumptions'];
type Source = components['schemas']['EconomicSource'];
const NUMBERS = [
  ['monthly_operations', 'Операций в месяц'], ['monthly_dataset_multiplier', 'Наборов заказов в месяц'],
  ['hourly_rate_tg', 'Стоимость часа, ₸'], ['material_use_fraction', 'Доля использования прироста, от 0 до 1'],
  ['ai_monthly_tg', 'ИИ в месяц, ₸'], ['hosting_monthly_tg', 'Хостинг в месяц, ₸'],
  ['support_monthly_tg', 'Поддержка в месяц, ₸'], ['implementation_tg', 'Разовое внедрение, ₸'],
] as const;
const BASES = [
  ['hourly_rate_basis', 'Основание стоимости часа'], ['monthly_volume_basis', 'Источник месячного объёма'],
  ['ai_cost_basis', 'Основание расходов на ИИ, хостинг и поддержку'],
  ['implementation_basis', 'Основание стоимости внедрения'], ['material_use_basis', 'Основание доли использования материала'],
] as const;

export function EconomicProjectionPanel({dataset}: {dataset: Dataset}) {
  const {client} = useApi();
  const query = {dataset_id: dataset.dataset_id};
  const sources = useQuery({queryKey: ['economics-sources', dataset.dataset_id], queryFn: () => client.get<components['schemas']['EconomicSources']>('/economics/scenarios/sources', {query})});
  const saved = useQuery({queryKey: ['economic-projections', dataset.dataset_id], queryFn: () => client.get<Projection[]>('/economics/projections', {query})});
  const [name, setName] = useState('Сценарий с допущениями');
  const [baseline, setBaseline] = useState('');
  const [final, setFinal] = useState('');
  const [assumptions, setAssumptions] = useState<Partial<Assumptions>>({});
  const [ranges, setRanges] = useState<Record<string, {low: string; high: string}>>({});
  const [seconds, setSeconds] = useState('');
  const [laborBasis, setLaborBasis] = useState('');
  const [projection, setProjection] = useState<Projection | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [key, setKey] = useState(newIdempotencyKey);
  const base = sources.data?.results.find(row => row.reference === baseline);
  const selectedFinal = sources.data?.results.find(row => row.reference === final);
  const comparable = Boolean(base && selectedFinal && baseline !== final && base.comparison_key === selectedFinal.comparison_key);
  const complete = [...NUMBERS, ...BASES].every(([field]) => String(assumptions[field] ?? '').trim());
  const rangesComplete = Object.values(ranges).every(range => (!range.low && !range.high) || Boolean(range.low && range.high));
  const laborValid = !seconds.trim() || (/^-?\d+(?:\.\d+)?$/.test(seconds.trim().replace(',', '.')) && Boolean(laborBasis.trim()));
  function changed() {setProjection(null); setKey(newIdempotencyKey());}
  function update(field: keyof Assumptions, value: string) {setAssumptions(current => ({...current, [field]: value})); changed();}
  async function calculate() {
    setBusy(true); setError(null);
    try {
      const value = await client.post<Projection>('/economics/projections', {
        dataset_id: dataset.dataset_id, name: name.trim(), baseline_ref: baseline, final_ref: final,
        assumptions: {...assumptions, sensitivity: Object.fromEntries(Object.entries(ranges).filter(([, range]) => range.low && range.high))}, assumed_saved_seconds: seconds.trim() ? seconds.trim().replace(',', '.') : null,
        labor_assumption_basis: laborBasis.trim(),
      }, {idempotencyKey: key});
      setProjection(value); setKey(newIdempotencyKey()); await saved.refetch();
    } catch (caught) {setError(caught); await sources.refetch();} finally {setBusy(false);}
  }
  const options = (rows: Source[]) => rows.map((row, index) => <option key={row.reference} value={row.reference}>Результат {index + 1}: {row.label} · {formatMoney(row.material_value_tg)}</option>);
  return <Panel title="Сценарий с допущениями" subtitle="Настоящие результаты раскроя и явно заданные предположения. Без вымышленных трудозамеров. Этот режим не подтверждает денежную экономию.">
    <div className="stack">
      <StatusBadge tone="warn">Сценарий — не измеренный эффект</StatusBadge>
      <label>Сохранённые расчёты с допущениями<select aria-label="Сохранённые расчёты с допущениями" value={projection?.projection_id ?? ''} onChange={event => setProjection(saved.data?.find(row => row.projection_id === event.target.value) ?? null)}><option value="">Новый расчёт</option>{saved.data?.map(row => <option key={row.projection_id} value={row.projection_id}>{row.name} · {formatDateTime(row.created_at)}</option>)}</select></label>
      <h3>1. Сопоставимые результаты раскроя</h3>
      <Button onClick={() => {void sources.refetch(); void saved.refetch();}}>Обновить результаты раскроя</Button>
      {!sources.isLoading && !sources.data?.results.length && <p>Сначала выполните два расчёта на одинаковых исходных данных. Сценарий использует их реальные результаты.</p>}
      <label>Результат для сравнения<select aria-label="Результат для сравнения" value={baseline} onChange={event => {setBaseline(event.target.value); setFinal(''); changed();}}><option value="">Выберите исходный результат</option>{options(sources.data?.results ?? [])}</select></label>
      <label>Итоговый результат<select aria-label="Итоговый результат" value={final} onChange={event => {setFinal(event.target.value); changed();}}><option value="">Выберите сопоставимый результат</option>{options((sources.data?.results ?? []).filter(row => row.reference !== baseline && row.comparison_key === base?.comparison_key))}</select></label>
      {base && selectedFinal && <p>Оценка замещения материала: {formatMoney(base.material_value_tg)} → {formatMoney(selectedFinal.material_value_tg)}. Это не выручка и не подтверждённые продажи.</p>}
      <h3>2. Допущения и их основания</h3>
      <label>Название сценария<input value={name} onChange={event => {setName(event.target.value); changed();}} /></label>
      <div className="form-grid">{NUMBERS.map(([field, label]) => <label key={field}>{label}<input type="number" min="0" max={field === 'material_use_fraction' ? '1' : undefined} step="any" value={assumptions[field] ?? ''} onChange={event => update(field, event.target.value)} /></label>)}</div>
      {BASES.map(([field, label]) => <label key={field}>{label}<textarea value={assumptions[field] ?? ''} onChange={event => update(field, event.target.value)} /></label>)}
      <Details summary="Диапазоны чувствительности допущений">
        <p className="small">Нижнее и верхнее значения включают центральное допущение. Пустые поля означают отсутствие диапазона, а не нулевую неопределённость.</p>
        {NUMBERS.filter(([field]) => ['monthly_operations', 'monthly_dataset_multiplier', 'hourly_rate_tg', 'material_use_fraction'].includes(field)).map(([field, label]) => <div className="row wrap" key={field}><span>{label}</span>{(['low', 'high'] as const).map(side => <label key={side}>{side === 'low' ? 'Минимум' : 'Максимум'}<input aria-label={`${label}: ${side === 'low' ? 'минимум' : 'максимум'}`} type="number" min="0" max={field === 'material_use_fraction' ? '1' : undefined} step="any" value={ranges[field]?.[side] ?? ''} onChange={event => {
          setRanges(current => ({...current, [field]: {...(current[field] ?? {low: '', high: ''}), [side]: event.target.value}})); changed();
        }} /></label>)}</div>)}
        {!rangesComplete && <p role="alert">Для каждого диапазона укажите минимум и максимум либо очистите оба поля.</p>}
      </Details>
      <h3>3. Предполагаемое высвобождение времени — необязательно</h3>
      <label>Предполагаемая разница времени на операцию, секунд<input inputMode="decimal" value={seconds} onChange={event => {setSeconds(event.target.value); changed();}} placeholder="Неизвестно — оставьте пустым" /></label>
      <p className="small">Положительное число — операция быстрее, отрицательное — медленнее. Это предположение, а не человеческое измерение.</p>
      <label>Основание предположения о времени<textarea value={laborBasis} onChange={event => {setLaborBasis(event.target.value); changed();}} /></label>
      {!seconds.trim() && <p>Экономия времени не включена: нет заданного предположения.</p>}
      {!laborValid && <p role="alert">Укажите число секунд и основание предположения либо оставьте секунды пустыми.</p>}
      <Button variant="primary" busy={busy} disabled={!comparable || !complete || !rangesComplete || !laborValid || !name.trim()} onClick={calculate}>Рассчитать с допущениями</Button>
      {projection && <section className="stack" aria-label="Результат сценария с допущениями"><h3>{projection.name}</h3>
        <StatusBadge tone="warn">Не подтверждённая денежная экономия</StatusBadge>
        <dl className="facts"><dt>Месячный эффект материала</dt><dd>{formatMoney(projection.results.monthly_material_effect_tg)}</dd><dt>Оценка высвобождённого времени</dt><dd>{projection.results.labor_status === 'not_included' ? 'Не включено: время неизвестно' : `${formatMoney(projection.results.labor_capacity_value_tg)} — по допущению`}</dd><dt>Месячные расходы</dt><dd>{formatMoney(projection.results.monthly_costs_tg)}</dd><dt>Чистый сценарный эффект</dt><dd>{formatMoney(projection.results.scenario_net_effect_tg)}</dd><dt>Диапазон по допущениям</dt><dd>{formatMoney(projection.results.net_range_low_tg)} — {formatMoney(projection.results.net_range_high_tg)}</dd><dt>Окупаемость</dt><dd>{projection.results.payback_months == null ? 'Не достигается в этом сценарии' : `${Number(projection.results.payback_months).toLocaleString('ru-RU', {maximumFractionDigits: 2})} мес.`}</dd></dl>
        {projection.warnings.map((warning, index) => <p key={index}>{warning}</p>)}
        <a className="btn btn-secondary" href={`/api/v1/economics/projections/${encodeURIComponent(projection.projection_id)}/pdf?dataset_id=${encodeURIComponent(dataset.dataset_id)}`} download>Скачать сценарный PDF</a>
        <Details summary="Сохранённые основания расчёта"><p>{projection.assumptions.monthly_volume_basis}</p><p>{projection.assumptions.hourly_rate_basis}</p><p>{projection.assumptions.ai_cost_basis}</p><p>{projection.assumptions.implementation_basis}</p><p>{projection.assumptions.material_use_basis}</p><p>{projection.labor_assumption_basis || 'Время не включено.'}</p></Details>
      </section>}
      {(error ?? sources.error ?? saved.error) != null && <ErrorState error={error ?? sources.error ?? saved.error} />}
    </div>
  </Panel>;
}
