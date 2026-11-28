import {useEffect, useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import {useApi} from '../../api/context';
import {formatDateTime, formatDims} from '../../lib/format';
import {Button, Details, ErrorState, StatusBadge} from '../../ui/kit';
import {ProductionProgramView} from '../cutting/ProductionProgramPanel';
import {humanActor} from '../../ui/human';

export type ExecutionDetail = components['schemas']['ExecutionDetail'];
export type ExecutionRef = {execution_ref: string; execution_version: number};
export const EXECUTION_STATES: Record<string, string> = {recorded: 'Записаны детали', prepared: 'Программа подготовлена', in_progress: 'Резы выполнены частично', ready_for_confirmation: 'Готово к подтверждению расхода', consumed: 'Расход подтверждён', stale: 'Требуется перепроверка', source_history: 'Исходная запись, сохранённая в истории'};

export function useExecutionSummaries(datasetId: string, kind: 'order' | 'basket', id: string) {
  const {client} = useApi();
  return useQuery({queryKey: ['execution-history', datasetId, kind, id], queryFn: () => client.get<components['schemas']['ExecutionSummary'][]>('/cutting/executions', {query: {dataset_id: datasetId, subject_type: kind, subject_id: id, include_source_history: true, limit: 100}})});
}

export function ExecutionHistory({datasetId, kind, subjectId, onResume}: {datasetId: string; kind: 'order' | 'basket'; subjectId: string; onResume?: (value: ExecutionDetail) => void}) {
  const {client} = useApi(); const summaries = useExecutionSummaries(datasetId, kind, subjectId);
  const [selected, setSelected] = useState(''); const [detail, setDetail] = useState<ExecutionDetail | null>(null); const [busy, setBusy] = useState(false); const [error, setError] = useState<unknown>(null);
  useEffect(() => {setSelected(''); setDetail(null); setError(null);}, [datasetId, kind, subjectId]);
  const currentId = selected || summaries.data?.find(value => value.state === 'in_progress' || value.state === 'ready_for_confirmation')?.execution_ref || summaries.data?.[0]?.execution_ref || '';
  async function load() {
    if (!currentId) return; setBusy(true); setError(null);
    try {const value = await client.get<ExecutionDetail>(`/cutting/executions/${encodeURIComponent(currentId)}`, {query: {dataset_id: datasetId}}); setDetail(value);
      const active = summaries.data?.find(row => row.state === 'in_progress' || row.state === 'ready_for_confirmation');
      if (onResume && (!active || active.execution_ref === value.summary.execution_ref) && ['recorded', 'prepared', 'in_progress', 'ready_for_confirmation'].includes(value.summary.state)) onResume(value);
    } catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  return <Details summary="Сохранённые исполнения и фактические операции"><div className="stack">
    {!summaries.isLoading && !summaries.data?.length && <p>Исполнений пока нет. Они появляются после отдельной записи проверенных деталей.</p>}
    <label>Выбрать сохранённое исполнение<select aria-label="Выбрать сохранённое исполнение" value={currentId} onChange={event => setSelected(event.target.value)}><option value="">Выберите запись</option>{summaries.data?.map(value => <option key={value.execution_ref} value={value.execution_ref}>{formatDateTime(value.created_at)} · {EXECUTION_STATES[value.state]} · {humanActor(value.operator)}</option>)}</select></label>
    <Button busy={busy} disabled={!currentId} onClick={load}>{onResume ? 'Открыть или продолжить сохранённое исполнение' : 'Открыть историю исполнения'}</Button>
    {detail && <><StatusBadge tone={detail.summary.state === 'in_progress' ? 'warn' : detail.summary.state === 'consumed' ? 'ok' : 'info'}>{EXECUTION_STATES[detail.summary.state]}</StatusBadge><p>Сотрудник: {humanActor(detail.summary.operator)}. {detail.summary.note}</p>
      {onResume && summaries.data?.some(row => (row.state === 'in_progress' || row.state === 'ready_for_confirmation') && row.execution_ref !== detail.summary.execution_ref) && <p>Эта запись открыта только для просмотра: физические операции начаты в другом сохранённом исполнении этого заказа. Выберите запись с частичными операциями или готовую к подтверждению расхода.</p>}
      {detail.summary.material_use_id && <p>Фактический расход подтверждён в неизменяемом журнале. Это запись сотрудника, не показание датчика.</p>}
      {detail.programs.map(program => <section key={program.remnant_id}><h4>Программа куска {program.remnant_id}</h4><ProductionProgramView program={program} /></section>)}
      <ul>{detail.output_sets.flatMap(set => set.children.map((child, index) => <li key={`${set.remnant_id}:${index}`}>Выход {index + 1} из куска {set.remnant_id}: {formatDims(child.dimensions)}, слева {child.x_mm ?? 'не указано'} мм, снизу {child.y_mm ?? 'не указано'} мм, {child.location_raw}</li>))}</ul>
      <Details summary="Версии исполнения для поддержки"><p>{detail.summary.execution_ref} · версия {detail.summary.execution_version}</p><p>Идентификатор сотрудника: {detail.summary.operator}</p></Details>
    </>}
    {(error ?? summaries.error) != null && <ErrorState error={error ?? summaries.error} />}
  </div></Details>;
}
