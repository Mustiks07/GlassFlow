import {useEffect, useState} from 'react';
import {useQuery, useQueryClient} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import {useApi} from '../../api/context';
import {newIdempotencyKey} from '../../api/client';
import {formatDims} from '../../lib/format';
import {Button, ErrorState, StatusBadge} from '../../ui/kit';
import {asProductionProfile, emptyProfile, ProductionProfileFields, ProductionProgramView} from '../cutting/ProductionProgramPanel';
import type {ExecutionDetail, ExecutionRef} from './ExecutionHistory';
import {OutputIdentityPanel} from './OutputIdentityPanel';

type Evidence = components['schemas']['ProductionProgramEvidence'];
type Progress = components['schemas']['ExecutionProgress'];

export function ProductionExecutionPanel({datasetId, reference, parentIds, prepare, onReference, onProgress}: {datasetId: string; reference: ExecutionRef | null; parentIds: string[]; prepare: (operator: string, note: string) => Promise<ExecutionRef>; onReference: (value: ExecutionRef) => void; onProgress: (complete: boolean, started: boolean) => void}) {
  const {client} = useApi(); const queries = useQueryClient();
  const detail = useQuery({queryKey: ['cut-execution', datasetId, reference?.execution_ref], enabled: Boolean(reference), queryFn: () => client.get<ExecutionDetail>(`/cutting/executions/${encodeURIComponent(reference!.execution_ref)}`, {query: {dataset_id: datasetId}})});
  const [profileForm, setProfileForm] = useState(emptyProfile); const [evidence, setEvidence] = useState<Evidence[]>([]); const [sourceRef, setSourceRef] = useState<ExecutionRef | null>(null);
  const [outputs, setOutputs] = useState<Record<string, {selected: boolean; location: string}>>({});
  const [counts, setCounts] = useState<Record<string, string>>({}); const [progress, setProgress] = useState<Progress | null>(null); const [checked, setChecked] = useState(false); const [operator, setOperator] = useState(''); const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false); const [error, setError] = useState<unknown>(null); const [key, setKey] = useState(newIdempotencyKey);
  const profile = asProductionProfile(profileForm); const attached = detail.data?.summary.production_recorded ?? false;
  const programs = attached ? detail.data?.programs ?? [] : evidence.map(value => value.program);
  const liveProgress = progress ?? detail.data?.summary.progress ?? null;
  useEffect(() => {setProgress(null); setCounts({}); setChecked(false);}, [reference?.execution_ref]);
  useEffect(() => {const saved = detail.data?.summary.progress; if (saved) {setProgress(saved); setCounts(Object.fromEntries(Object.entries(saved.completed_operations).map(([id, count]) => [id, String(count)])));}}, [detail.data]);
  useEffect(() => {onProgress(liveProgress?.complete ?? false, Object.values(liveProgress?.completed_operations ?? {}).some(count => count > 0));}, [liveProgress, onProgress]);
  async function generate() {
    if (!profile) return; setBusy(true); setError(null);
    try {const ref = reference ?? await prepare(profile.confirmed_by, profile.note); setSourceRef(ref); const values: Evidence[] = [];
      for (const id of parentIds) values.push(await client.post<Evidence>('/cutting/cut-program', {dataset_id: datasetId, ...ref, remnant_id: id, profile}));
      setEvidence(values); setOutputs({}); setKey(newIdempotencyKey());
    } catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  const allCertified = evidence.length === parentIds.length && evidence.length > 0 && evidence.every(value => value.replay?.sequence_verified);
  const outputLocationsReady = Object.values(outputs).every(value => !value.selected || Boolean(value.location.trim()));
  async function attach() {
    if (!sourceRef || !profile || !allCertified || !outputLocationsReady || !checked) return; setBusy(true); setError(null);
    try {const value = await client.post<components['schemas']['ProductionAttachmentEvidence']>(`/cutting/executions/${encodeURIComponent(sourceRef.execution_ref)}/production`, {dataset_id: datasetId, expected_version: sourceRef.execution_version, operator: profile.confirmed_by, note: profile.note, programs: evidence.map(value => value.program),
      output_sets: evidence.map(value => ({remnant_id: value.program.remnant_id, children: Object.entries(value.replay!.offcuts).filter(([node]) => outputs[`${value.program.remnant_id}:${node}`]?.selected).map(([node, rectangle]) => ({dimensions: {length_mm: rectangle.length_mm, width_mm: rectangle.width_mm}, x_mm: rectangle.x_mm, y_mm: rectangle.y_mm, location_raw: outputs[`${value.program.remnant_id}:${node}`].location.trim()}))}))}, {idempotencyKey: key});
      onReference(value); setOperator(profile.confirmed_by); setNote(profile.note); setChecked(false); setKey(newIdempotencyKey());
      await queries.invalidateQueries({queryKey: ['execution-history', datasetId]});
    } catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  const progressValid = programs.length > 0 && programs.every(program => /^\d+$/.test(counts[program.remnant_id] ?? String(liveProgress?.completed_operations[program.remnant_id] ?? 0)) && Number(counts[program.remnant_id] ?? liveProgress?.completed_operations[program.remnant_id] ?? 0) <= program.operations.length && Number(counts[program.remnant_id] ?? liveProgress?.completed_operations[program.remnant_id] ?? 0) >= (liveProgress?.completed_operations[program.remnant_id] ?? 0));
  async function recordProgress() {
    if (!reference || !checked || !operator.trim() || !note.trim() || !progressValid) return; setBusy(true); setError(null);
    try {const value = await client.post<Progress>(`/cutting/executions/${encodeURIComponent(reference.execution_ref)}/progress`, {dataset_id: datasetId, expected_version: liveProgress?.version ?? 0, completed_operations: Object.fromEntries(programs.map(program => [program.remnant_id, Number(counts[program.remnant_id] ?? liveProgress?.completed_operations[program.remnant_id] ?? 0)])), operator: operator.trim(), note: note.trim()}, {idempotencyKey: key});
      setProgress(value); setChecked(false); setKey(newIdempotencyKey()); await queries.invalidateQueries({queryKey: ['execution-history', datasetId]});
    } catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  return <section className="stack" aria-label="Производственная программа исполнения">
    {!attached && <><ProductionProfileFields value={profileForm} onChange={value => {setProfileForm(value); setEvidence([]); setChecked(false);}} /><Button busy={busy} disabled={!profile || !parentIds.length} onClick={generate}>Построить программы фактического исполнения</Button>
      {evidence.map(value => <section className="stack" key={value.program.remnant_id}><h4>Кусок {value.program.remnant_id}</h4><ProductionProgramView program={value.program} replay={value.replay} />{value.replay && Object.entries(value.replay.offcuts).map(([node, rectangle], index) => {const id = `${value.program.remnant_id}:${node}`; return <div className="row wrap" key={node}><label><input type="checkbox" aria-label={`Сохранить выход ${value.program.remnant_id} ${index + 1}`} checked={outputs[id]?.selected ?? false} onChange={event => {setOutputs(current => ({...current, [id]: {selected: event.target.checked, location: current[id]?.location ?? ''}})); setChecked(false); setKey(newIdempotencyKey());}} /> Выход {index + 1}: {formatDims({length_mm: rectangle.length_mm, width_mm: rectangle.width_mm})}, слева {rectangle.x_mm}, снизу {rectangle.y_mm} мм</label>{outputs[id]?.selected && <label>Место выхода<input aria-label={`Место выхода ${value.program.remnant_id} ${index + 1}`} value={outputs[id].location} onChange={event => {setOutputs(current => ({...current, [id]: {...current[id], location: event.target.value}})); setChecked(false); setKey(newIdempotencyKey());}} /></label>}</div>;})}</section>)}
      {evidence.length > 0 && <><p>Выбранные выходы ещё не доступны на складе. После работ их нужно сверить и отдельно подтвердить фактический расход. Исходная запись исполнения сохраняется, программа получит свою запись.</p><label><input type="checkbox" checked={checked} onChange={event => setChecked(event.target.checked)} /> Я проверил программы, выбранные выходы и места хранения</label><Button busy={busy} disabled={!allCertified || !outputLocationsReady || !checked} onClick={attach}>Закрепить программы и выходы исполнения</Button></>}
    </>}
    {attached && <><StatusBadge tone={liveProgress?.complete ? 'ok' : 'warn'}>{liveProgress?.complete ? 'Все операции программы отмечены выполненными' : 'Программа закреплена; фактическое выполнение ещё не подтверждено полностью'}</StatusBadge>
      {detail.data && <><ul>{detail.data.output_sets.flatMap(set => set.children.map((child, index) => <li key={`${set.remnant_id}:${index}`}>Выход {index + 1} из куска {set.remnant_id}: {formatDims(child.dimensions)} · {child.location_raw} · складская метка {child.remnant_id ?? 'требуется проверка'}</li>))}</ul><OutputIdentityPanel key={detail.data.summary.execution_ref} datasetId={datasetId} detail={detail.data} /></>}
      {programs.map(program => <section key={program.remnant_id}><h4>Кусок {program.remnant_id}</h4><ProductionProgramView program={program} /><label>Сколько операций фактически выполнено из {program.operations.length}<input aria-label={`Выполнено операций куска ${program.remnant_id}`} type="number" min={liveProgress?.completed_operations[program.remnant_id] ?? 0} max={program.operations.length} step="1" value={counts[program.remnant_id] ?? liveProgress?.completed_operations[program.remnant_id] ?? 0} onChange={event => {setCounts(current => ({...current, [program.remnant_id]: event.target.value})); setChecked(false); setKey(newIdempotencyKey());}} /></label></section>)}
      <label>Сотрудник, подтвердивший операции<input aria-label="Операции: сотрудник" value={operator} onChange={event => {setOperator(event.target.value); setChecked(false); setKey(newIdempotencyKey());}} /></label><label>Результат проверки выполненных операций<textarea aria-label="Операции: результат проверки" value={note} onChange={event => {setNote(event.target.value); setChecked(false); setKey(newIdempotencyKey());}} /></label>
      <label><input type="checkbox" checked={checked} onChange={event => setChecked(event.target.checked)} /> Я сверил фактически выполненные операции, это не данные датчика</label><Button busy={busy} disabled={!checked || !operator.trim() || !note.trim() || !progressValid} onClick={recordProgress}>Записать фактически выполненные операции</Button>
      <p>При частичном выполнении смена геометрии, повторное исполнение с новым номером и освобождение материала заблокированы. После всех операций остаётся отдельное подтверждение фактического расхода.</p>
    </>}
    {(error ?? detail.error) != null && <ErrorState error={error ?? detail.error} />}
  </section>;
}
