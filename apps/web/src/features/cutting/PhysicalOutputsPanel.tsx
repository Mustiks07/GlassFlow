import {useMemo, useState} from 'react';
import {useQuery, useQueryClient} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import type {Dataset, Material, Remnant} from '../../api/types';
import {useApi} from '../../api/context';
import {newIdempotencyKey} from '../../api/client';
import {formatDateTime, formatDims} from '../../lib/format';
import {parseLength} from '../../lib/units';
import {Button, Details, ErrorState, Panel, StatusBadge} from '../../ui/kit';
import {humanActor, humanText} from '../../ui/human';

type ChildRequest = components['schemas']['ChildRemnantsRequest'];
type Usage = components['schemas']['MaterialUseRecord'];
type Audit = {parents: {parent_remnant_id: string; area_exceeded: boolean; unverified_children: string[]}[]};
type Entry = {id?: string; length: string; width: string; location: string; x: string; y: string};
const blank = (): Entry => ({length: '', width: '', location: '', x: '', y: ''});

export function PhysicalOutputsPanel({dataset, remnants, materials}: {dataset: Dataset; remnants: Remnant[]; materials: Map<string, Material>}) {
  const {client} = useApi();
  const [open, setOpen] = useState(false);
  const [parentId, setParentId] = useState('');
  const parents = remnants.filter(remnant => remnant.status === 'consumed');
  const parent = parents.find(remnant => remnant.remnant_id === parentId);
  const children = useMemo(() => remnants.filter(remnant => remnant.parent_remnant_id === parentId), [remnants, parentId]);
  const usages = useQuery({queryKey: ['material-use', dataset.dataset_id], enabled: open, queryFn: () => client.get<Usage[]>('/material-use', {query: {dataset_id: dataset.dataset_id}})});
  const audit = useQuery({queryKey: ['material-balance-audit', dataset.dataset_id], enabled: open, queryFn: () => client.get<Audit>('/cutting/material-balance-audit', {query: {dataset_id: dataset.dataset_id}})});
  return <Panel title="Остатки после фактического раскроя" subtitle="Проверенные выходы связаны с подтверждённым расходом. Неизвестная геометрия сохраняется отдельно и недоступна для резерва.">
    <details className="details" onToggle={event => setOpen(event.currentTarget.open)}><summary>Зарегистрировать или проверить дочерние остатки</summary>
      <div className="stack">
        <label>Исходный списанный кусок<select value={parentId} onChange={event => setParentId(event.target.value)}><option value="">Выберите кусок</option>{parents.map(remnant => <option key={remnant.remnant_id} value={remnant.remnant_id}>{remnant.remnant_id} · {materials.get(remnant.material_id)?.name ?? 'Материал без названия'} · {formatDims(remnant.dimensions)} · {remnant.location_raw}</option>)}</select></label>
        {!parents.length && <p>Сначала подтвердите фактический расход через «Заказы и склад». План или резерв сами по себе не являются исполнением.</p>}
        {parent && <OutputForm key={`${parent.remnant_id}:${parent.version}`} dataset={dataset} parent={parent} children={children} usages={usages.data ?? []} />}
        {audit.data && <p>Наборов выходов, требующих проверки: {audit.data.parents.filter(row => row.area_exceeded || row.unverified_children.length > 0).length}. Проверка не удаляет историю и не снимает чужие резервы.</p>}
        {(usages.error ?? audit.error) != null && <ErrorState error={usages.error ?? audit.error} onRetry={() => {void usages.refetch(); void audit.refetch();}} />}
      </div>
    </details>
  </Panel>;
}

function OutputForm({dataset, parent, children, usages}: {dataset: Dataset; parent: Remnant; children: Remnant[]; usages: Usage[]}) {
  const {client} = useApi();
  const queries = useQueryClient();
  const existing = children.length > 0;
  const [entries, setEntries] = useState<Entry[]>(() => existing ? children.map(child => ({id: child.remnant_id, length: String(child.dimensions.length_mm), width: String(child.dimensions.width_mm), location: child.location_raw, x: '', y: ''})) : [blank()]);
  const [executionId, setExecutionId] = useState('');
  const [operator, setOperator] = useState('');
  const [note, setNote] = useState('');
  const [checked, setChecked] = useState(false);
  const [key, setKey] = useState(newIdempotencyKey);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [result, setResult] = useState<components['schemas']['InventoryChange'] | null>(null);
  const executions = usages.filter(usage => Object.hasOwn(usage.receipt.assessment.scope.remnant_versions, parent.remnant_id));
  const execution = executions.find(usage => usage.usage_id === executionId)?.receipt.assessment;
  const parsed = entries.map(entry => ({length: parseLength(entry.length), width: parseLength(entry.width)}));
  const dimensionsValid = entries.every((entry, index) => parsed[index].length.ok && parsed[index].width.ok && entry.location.trim());
  const positionsValid = entries.every(entry => /^\d+$/.test(entry.x) && /^\d+$/.test(entry.y) && Number.isSafeInteger(Number(entry.x)) && Number.isSafeInteger(Number(entry.y)));
  const verificationPossible = dimensionsValid && positionsValid && execution && operator.trim() && checked;
  const allWithdrawn = children.every(child => child.status === 'withdrawn');
  function edit(index: number, field: keyof Entry, value: string) {setEntries(current => current.map((entry, row) => row === index ? {...entry, [field]: value} : entry)); setChecked(false); setKey(newIdempotencyKey()); setResult(null);}
  async function submit(verify: boolean) {
    if (!dimensionsValid || (verify && !verificationPossible)) return;
    setBusy(true); setError(null);
    const body: ChildRequest = {
      dataset_id: dataset.dataset_id, expected_version: parent.version ?? 0,
      children: entries.map((entry, index) => ({remnant_id: entry.id, dimensions: {length_mm: parsed[index].length.ok ? parsed[index].length.mm : 0, width_mm: parsed[index].width.ok ? parsed[index].width.mm : 0}, location_raw: entry.location.trim(),
        x_mm: /^\d+$/.test(entry.x) ? Number(entry.x) : null, y_mm: /^\d+$/.test(entry.y) ? Number(entry.y) : null})),
      execution_ref: verify ? execution!.execution_ref : null,
      execution_version: verify ? execution!.execution_version : null,
      operator: operator.trim(), note: note.trim(),
    };
    try {
      const value = await client.post<components['schemas']['InventoryChange']>(`/remnants/${encodeURIComponent(parent.remnant_id)}/children${existing ? '/verify' : ''}`, body, {idempotencyKey: key});
      setResult(value); setKey(newIdempotencyKey());
      await queries.invalidateQueries({queryKey: ['remnants', dataset.dataset_id]});
      await queries.invalidateQueries({queryKey: ['material-balance-audit', dataset.dataset_id]});
    } catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  return <div className="stack" aria-label="Фактические дочерние остатки">
    <p>Родитель: {formatDims(parent.dimensions)}. Координаты отсчитываются от нижнего левого угла; это фактический замер, не подсказка алгоритма.</p>
    {existing && <p>Уже зарегистрировано выходов: {children.length}. Проверяется весь набор с прежними номерами и размерами; новые копии не создаются.</p>}
    {entries.map((entry, index) => <fieldset className="stack" key={entry.id ?? index}><legend>{entry.id ? `Кусок ${entry.id}` : `Новый выход ${index + 1}`}</legend><div className="form-grid">
      <label>Длина дочернего куска, мм<input aria-label={`Выход ${index + 1}: длина`} disabled={existing} value={entry.length} onChange={event => edit(index, 'length', event.target.value)} /></label>
      <label>Ширина дочернего куска, мм<input aria-label={`Выход ${index + 1}: ширина`} disabled={existing} value={entry.width} onChange={event => edit(index, 'width', event.target.value)} /></label>
      <label>Место хранения<input aria-label={`Выход ${index + 1}: место`} disabled={existing} value={entry.location} onChange={event => edit(index, 'location', event.target.value)} /></label>
      <label>Отступ слева, мм<input aria-label={`Выход ${index + 1}: отступ слева`} inputMode="numeric" value={entry.x} onChange={event => edit(index, 'x', event.target.value)} /></label>
      <label>Отступ снизу, мм<input aria-label={`Выход ${index + 1}: отступ снизу`} inputMode="numeric" value={entry.y} onChange={event => edit(index, 'y', event.target.value)} /></label>
    </div>{!existing && entries.length > 1 && <Button onClick={() => {setEntries(current => current.filter((_, row) => row !== index)); setChecked(false); setKey(newIdempotencyKey());}}>Убрать этот выход</Button>}</fieldset>)}
    {!existing && <Button onClick={() => {setEntries(current => [...current, blank()]); setChecked(false); setKey(newIdempotencyKey());}}>Добавить ещё выход</Button>}
    <label>Подтверждённое исполнение<select value={executionId} onChange={event => {setExecutionId(event.target.value); setChecked(false); setKey(newIdempotencyKey());}}><option value="">Без подтверждения — только черновик</option>{executions.map(usage => <option key={usage.usage_id} value={usage.usage_id}>{formatDateTime(usage.created_at)} · {humanActor(usage.operator)} · версия {usage.receipt.assessment.execution_version}</option>)}</select></label>
    {executionId && <Details summary="Сведения о сотруднике исполнения для поддержки"><p>Идентификатор сотрудника: {executions.find(usage => usage.usage_id === executionId)?.operator}</p></Details>}
    <label>Проверивший сотрудник<input value={operator} onChange={event => {setOperator(event.target.value); setChecked(false); setKey(newIdempotencyKey());}} /></label>
    <label>Основание и результат осмотра<textarea value={note} onChange={event => {setNote(event.target.value); setKey(newIdempotencyKey());}} /></label>
    <p className="small">Черновик недоступен для подбора и резерва. Для постановки на склад нужны подтверждённый расход, координаты каждого выхода и проверка непересечения с деталями и другими выходами.</p>
    <label><input type="checkbox" checked={checked} onChange={event => setChecked(event.target.checked)} /> Я проверил фактические размеры, координаты и все выходы этого исполнения</label>
    <div className="row wrap">{!existing && <Button busy={busy} disabled={!dimensionsValid} onClick={() => void submit(false)}>Сохранить черновик — не на складе</Button>}<Button variant="primary" busy={busy} disabled={!verificationPossible || !allWithdrawn} onClick={() => void submit(true)}>{existing ? 'Проверить весь набор и поставить на склад' : 'Подтвердить выходы и поставить на склад'}</Button></div>
    {existing && !allWithdrawn && <p>Выходы уже проверены или их состояние изменилось. Повторное создание/подтверждение не допускается.</p>}
    {result && <StatusBadge tone={result.children?.every(child => child.status === 'available') ? 'ok' : 'warn'}>{result.children?.every(child => child.status === 'available') ? 'Выходы проверены и доступны на складе' : 'Сохранено: требуется проверка, резерв запрещён'}</StatusBadge>}
    {error != null && <ErrorState error={error} />}
    {parent.status_reason && <p className="small">{humanText(parent.status_reason)}</p>}
  </div>;
}
