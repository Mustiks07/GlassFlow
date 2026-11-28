import {useState} from 'react';
import {useQueryClient} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import {useApi} from '../../api/context';
import {newIdempotencyKey} from '../../api/client';
import {formatDims} from '../../lib/format';
import {Button, Details, ErrorState} from '../../ui/kit';
import type {ExecutionDetail} from './ExecutionHistory';

export function OutputIdentityPanel({datasetId, detail}: {datasetId: string; detail: ExecutionDetail}) {
  const {client} = useApi(); const queries = useQueryClient();
  const [labels, setLabels] = useState<Record<string, string>>({}); const [operator, setOperator] = useState(''); const [note, setNote] = useState(''); const [checked, setChecked] = useState(false); const [busy, setBusy] = useState(false); const [error, setError] = useState<unknown>(null); const [saved, setSaved] = useState(false); const [key, setKey] = useState(newIdempotencyKey);
  const slots = detail.output_sets.flatMap(set => set.children.map((child, index) => ({parent: set.remnant_id, index, child, key: `${set.remnant_id}:${index}`})));
  const replacements = slots.filter(slot => Object.hasOwn(labels, slot.key)).map(slot => ({parent_remnant_id: slot.parent, child_index: slot.index, remnant_id: labels[slot.key].trim() || null}));
  function changed() {setChecked(false); setSaved(false); setKey(newIdempotencyKey());}
  async function save() {
    if (!checked || !operator.trim() || !note.trim() || !replacements.length) return; setBusy(true); setError(null);
    try {await client.post<components['schemas']['OutputIdentityEvidence']>(`/cutting/executions/${encodeURIComponent(detail.summary.execution_ref)}/output-identities`, {dataset_id: datasetId, expected_version: detail.summary.identity_version ?? 0, replacements, operator: operator.trim(), note: note.trim()}, {idempotencyKey: key}); setLabels({}); setChecked(false); setSaved(true); setKey(newIdempotencyKey()); await queries.invalidateQueries({queryKey: ['cut-execution', datasetId, detail.summary.execution_ref]}); await queries.invalidateQueries({queryKey: ['execution-history', datasetId]});}
    catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  if (!slots.length || detail.summary.material_use_id) return null;
  return <Details summary="Исправить складские метки выходов"><div className="stack"><p>Меняется только метка будущего складского куска. Геометрия, программа и выполненные операции сохраняются. Материал ещё не появляется на складе; после подтверждения расхода этот способ переименования недоступен.</p>
    {slots.map((slot, index) => <label key={slot.key}>Метка выхода {index + 1} · {formatDims(slot.child.dimensions)} · {slot.child.location_raw}<input aria-label={`Складская метка выхода ${index + 1}`} value={labels[slot.key] ?? slot.child.remnant_id ?? ''} placeholder="Пусто — подобрать свободную метку" onChange={event => {setLabels(current => ({...current, [slot.key]: event.target.value})); changed();}} /></label>)}
    <p className="small">Оставьте изменяемое поле пустым, чтобы система выбрала свободную метку. Уже занятые складом или другим выходом метки отклоняются.</p>
    <label>Кто проверил метки<input aria-label="Метки выходов: сотрудник" value={operator} onChange={event => {setOperator(event.target.value); changed();}} /></label><label>Причина исправления меток<textarea aria-label="Метки выходов: причина" value={note} onChange={event => {setNote(event.target.value); changed();}} /></label>
    <label><input type="checkbox" checked={checked} onChange={event => setChecked(event.target.checked)} /> Я проверил метки; размеры, места и выполненные операции не меняются</label><Button busy={busy} disabled={!checked || !operator.trim() || !note.trim() || !replacements.length} onClick={save}>Сохранить исправленные метки выходов</Button>
    {saved && <p role="status">Свободные метки сохранены. Физические операции и геометрия не изменены.</p>}{error != null && <ErrorState error={error} />}
  </div></Details>;
}
