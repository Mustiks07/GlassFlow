import {useState} from 'react';
import {useQuery, useQueryClient} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import {useApi} from '../../api/context';
import {newIdempotencyKey} from '../../api/client';
import {formatAreaM2, formatDateTime, formatDims, formatMoney} from '../../lib/format';
import {parseLength} from '../../lib/units';
import {Button, Details, ErrorState, StatusBadge, TableWrap} from '../../ui/kit';
import {humanText} from '../../ui/human';

type Catalog = components['schemas']['ProcurementCatalog'];
type Proposal = components['schemas']['ProcurementPlan'];
type Format = components['schemas']['SheetFormat'];
type Row = {name: string; material: string; length: string; width: string; price: string; basis: string; priceBasis: string; tempered: boolean};
const blank = (): Row => ({name: '', material: '', length: '', width: '', price: '', basis: '', priceBasis: '', tempered: false});
const fromFormat = (format: Format): Row => ({name: format.format_id, material: format.material_id, length: String(format.dimensions.length_mm), width: String(format.dimensions.width_mm), price: format.price_per_sheet_tg ?? '', basis: format.evidence_basis, priceBasis: format.price_basis ?? '', tempered: format.ready_tempered_product ?? false});

export function ProcurementPanel({datasetId, planId, revision, inventoryVersion, materialNames, mutable}: {datasetId: string; planId: string; revision: number; inventoryVersion: string; materialNames: Record<string, string>; mutable: boolean}) {
  const {client} = useApi(); const queries = useQueryClient();
  const query = {dataset_id: datasetId};
  const catalog = useQuery({queryKey: ['procurement-catalog', datasetId], queryFn: () => client.get<Catalog>('/procurement/catalog', {query, validate: value => typeof value === 'object' && value !== null && 'formats' in value && Array.isArray(value.formats) && 'version' in value && typeof value.version === 'number' && Number.isInteger(value.version)})});
  const plans = useQuery({queryKey: ['procurement-plans', datasetId], queryFn: () => client.get<Proposal[]>('/procurement/plans', {query})});
  const [draft, setDraft] = useState<Row[] | null>(null);
  const [operator, setOperator] = useState(''); const [confirmed, setConfirmed] = useState(false);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [inspections, setInspections] = useState<Record<string, {length: string; width: string; defect: '' | '0' | '1'}>>({});
  const [receiptRef, setReceiptRef] = useState(''); const [location, setLocation] = useState(''); const [note, setNote] = useState(''); const [received, setReceived] = useState(false);
  const [receiptWarnings, setReceiptWarnings] = useState<string[]>([]);
  const [busy, setBusy] = useState(false); const [error, setError] = useState<unknown>(null); const [receiptDone, setReceiptDone] = useState(false); const [key, setKey] = useState(newIdempotencyKey);
  const rows = draft ?? (catalog.data?.formats.map(fromFormat) ?? []);
  const parsed = rows.map(row => ({length: parseLength(row.length), width: parseLength(row.width)}));
  const valid = rows.every((row, index) => row.name.trim() && row.material && row.basis.trim() && parsed[index].length.ok && parsed[index].width.ok && (!row.price.trim() || (/^\d+(?:\.\d+)?$/.test(row.price.replace(',', '.')) && row.priceBasis.trim()))) && new Set(rows.map(row => row.name.trim())).size === rows.length;
  const inspectionsValid = selected.every(id => inspections[id]?.defect && parseLength(inspections[id]?.length ?? '').ok && parseLength(inspections[id]?.width ?? '').ok);
  function edit(index: number, field: keyof Row, value: string | boolean) {setDraft(rows.map((row, position) => position === index ? {...row, [field]: value} : row)); setConfirmed(false); setKey(newIdempotencyKey());}
  async function save() {
    if (!catalog.data || !valid || !operator.trim() || !confirmed) return;
    setBusy(true); setError(null);
    try {
      await client.request<Catalog>('PUT', '/procurement/catalog', {body: {dataset_id: datasetId, expected_version: catalog.data.version, operator: operator.trim(), human_confirmed: true,
        formats: rows.map((row, index) => ({format_id: row.name.trim(), material_id: row.material, dimensions: {length_mm: parsed[index].length.ok ? parsed[index].length.mm : 0, width_mm: parsed[index].width.ok ? parsed[index].width.mm : 0}, price_per_sheet_tg: row.price.trim() ? row.price.trim().replace(',', '.') : null, evidence_basis: row.basis.trim(), price_basis: row.priceBasis.trim(), ready_tempered_product: row.tempered}))}, idempotencyKey: key});
      setDraft(null); setConfirmed(false); setProposal(null); setKey(newIdempotencyKey()); await catalog.refetch();
    } catch (caught) {setError(caught); await catalog.refetch();} finally {setBusy(false);}
  }
  async function propose() {
    if (!catalog.data) return; setBusy(true); setError(null);
    try {const value = await client.post<Proposal>('/procurement/plans', {dataset_id: datasetId, plan_id: planId, revision, catalog_version: catalog.data.version, inventory_version: inventoryVersion}, {idempotencyKey: key}); setProposal(value); setSelected([]); setReceived(false); setReceiptDone(false); setKey(newIdempotencyKey()); await plans.refetch();}
    catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  async function receive() {
    if (!proposal || !selected.length || !received || !inspectionsValid) return; setBusy(true); setError(null);
    try {const receipt = await client.post<{warnings: string[]}>(`/procurement/plans/${encodeURIComponent(proposal.procurement_id)}/receive`, {dataset_id: datasetId, expected_version: proposal.version, receipt_ref: receiptRef.trim(), sheet_ids: selected, operator: operator.trim(), human_confirmed_received: true, human_confirmed_inspection: true,
      inspections: selected.map(id => {const sheet = proposal.sheets.find(sheet => sheet.sheet_id === id)!; const item = inspections[id]; const length = parseLength(item.length), width = parseLength(item.width); return {sheet_id: id, material_id: sheet.format.material_id, dimensions: {length_mm: length.ok ? length.mm : 0, width_mm: width.ok ? width.mm : 0}, defect: item.defect === '1'};}),
      location_raw: location.trim(), note: note.trim()}, {idempotencyKey: key});
      setReceiptWarnings(receipt.warnings.map(warning => proposal.sheets.reduce((text, sheet, index) => text.split(sheet.sheet_id).join(`№${index + 1}`), warning)));
      const refreshed = await client.get<Proposal>(`/procurement/plans/${encodeURIComponent(proposal.procurement_id)}`, {query}); setProposal(refreshed); setSelected([]); setReceived(false); setReceiptDone(true); setKey(newIdempotencyKey());
      await queries.invalidateQueries({queryKey: ['remnants', datasetId]}); await plans.refetch();
    } catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  return <section className="stack" aria-label="Новый материал по подтверждённым форматам"><h3>Форматы нового материала и поступление</h3>
    <p>Количество листов рассчитывается только по внесённым форматам. Цена целого листа отличается от оценки площади материала. Заказы поставщикам не отправляются.</p>
    {!mutable && <p>Для изменения справочника и учёта поступления откройте рабочую копию.</p>}
    <Details summary="Подтверждённые форматы и цены листов"><div className="stack">
      {!rows.length && <p>Форматы и закупочные цены не заданы. Универсального размера листа нет.</p>}
      {rows.map((row, index) => <fieldset key={index}><legend>Формат {index + 1}</legend><div className="form-grid">
        <label>Название или артикул формата<input aria-label={`Формат ${index + 1}: название`} value={row.name} disabled={!mutable} onChange={event => edit(index, 'name', event.target.value)} /></label>
        <label>Материал<select aria-label={`Формат ${index + 1}: материал`} value={row.material} disabled={!mutable} onChange={event => edit(index, 'material', event.target.value)}><option value="">Выберите</option>{Object.entries(materialNames).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
        <label>Длина, мм<input aria-label={`Формат ${index + 1}: длина`} value={row.length} disabled={!mutable} onChange={event => edit(index, 'length', event.target.value)} /></label>
        <label>Ширина, мм<input aria-label={`Формат ${index + 1}: ширина`} value={row.width} disabled={!mutable} onChange={event => edit(index, 'width', event.target.value)} /></label>
        <label>Цена целого листа, ₸<input aria-label={`Формат ${index + 1}: цена листа`} value={row.price} placeholder="Неизвестно — пусто" disabled={!mutable} onChange={event => edit(index, 'price', event.target.value)} /></label>
      </div><label>Источник формата<textarea aria-label={`Формат ${index + 1}: источник формата`} value={row.basis} disabled={!mutable} onChange={event => edit(index, 'basis', event.target.value)} /></label><label>Основание цены за целый лист<textarea aria-label={`Формат ${index + 1}: основание цены`} value={row.priceBasis} disabled={!mutable} onChange={event => edit(index, 'priceBasis', event.target.value)} /></label>
      <label><input type="checkbox" checked={row.tempered} disabled={!mutable} onChange={event => edit(index, 'tempered', event.target.checked)} /> Подтверждено готовое закалённое изделие именно этого размера</label>
      {mutable && <Button onClick={() => {setDraft(rows.filter((_, position) => position !== index)); setConfirmed(false); setKey(newIdempotencyKey());}}>Убрать формат {index + 1}</Button>}</fieldset>)}
      {mutable && <><Button onClick={() => {setDraft([...rows, blank()]); setConfirmed(false); setKey(newIdempotencyKey());}}>Добавить подтверждённый формат</Button>
      <label>Ответственный за справочник<input value={operator} onChange={event => {setOperator(event.target.value); setConfirmed(false); setKey(newIdempotencyKey());}} /></label>
      <label><input type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} /> Я проверил форматы и отдельные основания цен</label>
      <Button busy={busy} disabled={!catalog.data || !valid || !operator.trim() || !confirmed} onClick={save}>Сохранить подтверждённые форматы</Button></>}
    </div></Details>
    <Button busy={busy} disabled={!catalog.data || !mutable} onClick={propose}>Рассчитать потребность в новых листах</Button>
    <label>Сохранённые предложения новых листов<select aria-label="Сохранённые предложения новых листов" value={proposal?.procurement_id ?? ''} onChange={event => {setProposal(plans.data?.find(row => row.procurement_id === event.target.value) ?? null); setSelected([]); setReceived(false); setReceiptDone(false); setKey(newIdempotencyKey());}}><option value="">Выберите предложение</option>{plans.data?.filter(row => row.plan_id === planId && row.revision === revision).map(row => <option key={row.procurement_id} value={row.procurement_id}>{formatDateTime(row.created_at)} · {row.sheets.length} листов · версия справочника {row.catalog_version}</option>)}</select></label>
    {proposal && <><StatusBadge tone={proposal.status === 'needs_data' ? 'warn' : 'info'}>{proposal.status === 'needs_data' ? 'Не хватает данных о форматах или ценах' : proposal.status === 'received' ? 'Поступление всех листов подтверждено' : proposal.status === 'partially_received' ? 'Поступила часть листов' : 'Предложение, ещё не на складе'}</StatusBadge>
      <p>Цена целых листов: {proposal.total_sheet_price_tg == null ? 'Неизвестна — не заменяется нулём' : formatMoney(proposal.total_sheet_price_tg)}. Не распределено деталей: {proposal.unresolved_part_ids.length}. Официальное покрытие исходных остатков не увеличивается.</p>
      {proposal.warnings.map((warning, index) => <p key={index}>{humanText(warning, 'Предложение требует дополнительной проверки.')}</p>)}
      <TableWrap label="Предложенные новые листы"><table><thead><tr><th>Принять</th><th>Материал и формат</th><th>Деталей</th><th>Плановый остаток площади</th></tr></thead><tbody>{proposal.sheets.map((sheet, index) => <tr key={sheet.sheet_id}><td><input type="checkbox" aria-label={`Поступил лист ${index + 1}`} checked={selected.includes(sheet.sheet_id)} disabled={!mutable || proposal.received_sheet_ids?.includes(sheet.sheet_id) || proposal.catalog_version !== catalog.data?.version} onChange={event => {setSelected(current => event.target.checked ? [...current, sheet.sheet_id] : current.filter(id => id !== sheet.sheet_id)); if (event.target.checked) setInspections(current => ({...current, [sheet.sheet_id]: current[sheet.sheet_id] ?? {length: String(sheet.format.dimensions.length_mm), width: String(sheet.format.dimensions.width_mm), defect: ''}})); setReceived(false); setKey(newIdempotencyKey());}} />{proposal.received_sheet_ids?.includes(sheet.sheet_id) ? 'Уже поступил' : `Лист ${index + 1}`}</td><td>{materialNames[sheet.format.material_id] ?? 'Материал без названия'} · {formatDims(sheet.format.dimensions)}</td><td>{sheet.part_ids.length}<Details summary="Детали и координаты раскроя">{sheet.placements.map(placement => <p key={placement.part_id}>{placement.part_id}: слева {placement.x_mm} мм, снизу {placement.y_mm} мм{placement.rot ? ', с поворотом' : ''}</p>)}</Details></td><td>{formatAreaM2(sheet.proposed_remaining_area_mm2)}</td></tr>)}</tbody></table></TableWrap>
      {proposal.catalog_version !== catalog.data?.version && <p role="alert">Справочник изменился. Рассчитайте новое предложение перед подтверждением поступления.</p>}
      {mutable && proposal.sheets.some(sheet => !proposal.received_sheet_ids?.includes(sheet.sheet_id)) && <Details summary="Подтвердить фактическое поступление выбранных листов"><div className="stack"><p>Это запись уже полученного материала. Подтверждайте только после физического поступления; создание предложения не является закупкой или доставкой.</p>
        {selected.map((id, index) => <fieldset key={id}><legend>Осмотр выбранного листа {index + 1}</legend><p>Сверьте материал с предложением. Размеры ниже первоначально взяты из плана: подтвердите их замером и исправьте при расхождении.</p><div className="form-grid">{(['length', 'width'] as const).map(side => <label key={side}>{side === 'length' ? 'Фактическая длина, мм' : 'Фактическая ширина, мм'}<input aria-label={`Осмотр ${index + 1}: ${side === 'length' ? 'длина' : 'ширина'}`} value={inspections[id]?.[side] ?? ''} onChange={event => {setInspections(current => ({...current, [id]: {...current[id], [side]: event.target.value}})); setReceived(false); setKey(newIdempotencyKey());}} /></label>)}<label>Дефекты<select aria-label={`Осмотр ${index + 1}: дефекты`} value={inspections[id]?.defect ?? ''} onChange={event => {setInspections(current => ({...current, [id]: {...current[id], defect: event.target.value as '' | '0' | '1'}})); setReceived(false); setKey(newIdempotencyKey());}}><option value="">Не проверено — выберите</option><option value="0">Осмотрено, дефектов не отмечено</option><option value="1">Есть дефект</option></select></label></div></fieldset>)}
        <label>Номер документа поступления<input value={receiptRef} onChange={event => {setReceiptRef(event.target.value); setKey(newIdempotencyKey());}} /></label><label>Сотрудник склада<input value={operator} onChange={event => {setOperator(event.target.value); setReceived(false); setKey(newIdempotencyKey());}} /></label><label>Место поступивших листов<input value={location} onChange={event => {setLocation(event.target.value); setReceived(false); setKey(newIdempotencyKey());}} /></label><label>Результат приёмки<textarea value={note} onChange={event => {setNote(event.target.value); setReceived(false); setKey(newIdempotencyKey());}} /></label>
        <label><input type="checkbox" checked={received} onChange={event => setReceived(event.target.checked)} /> Я проверил поступление, материал, фактические размеры и дефекты каждого выбранного листа</label>
        <Button variant="primary" busy={busy} disabled={!received || !selected.length || !inspectionsValid || !receiptRef.trim() || !operator.trim() || !location.trim() || !note.trim() || proposal.catalog_version !== catalog.data?.version} onClick={receive}>Учесть фактически поступившие листы</Button>
      </div></Details>}
      {receiptDone && <StatusBadge tone="ok">Поступление записано один раз. Новые листы видны в рабочем складе.</StatusBadge>}
      {receiptDone && receiptWarnings.map((warning, index) => <p role="alert" key={index}>{warning}</p>)}
    </>}
    {(error ?? catalog.error ?? plans.error) != null && <ErrorState error={error ?? catalog.error ?? plans.error} />}
  </section>;
}
