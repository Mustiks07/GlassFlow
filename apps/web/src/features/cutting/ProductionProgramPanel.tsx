import {useEffect, useState} from 'react';
import {useQueryClient} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import type {CutPlan, Dataset, Remnant} from '../../api/types';
import {useApi} from '../../api/context';
import {newIdempotencyKey} from '../../api/client';
import {formatAreaM2, formatDims, formatMoney} from '../../lib/format';
import {useAppStore} from '../../state/store';
import {Button, Details, ErrorState, Panel, StatusBadge, TableWrap} from '../../ui/kit';

type Program = components['schemas']['ProductionProgram'];
type Replay = components['schemas']['ProductionReplayEvidence'];
type Evidence = components['schemas']['ProductionProgramEvidence'];
export type ProfileForm = {equipment: string; kerf: string; operator: string; basis: string; confirmed: boolean};
export const emptyProfile: ProfileForm = {equipment: '', kerf: '', operator: '', basis: '', confirmed: false};

export function asProductionProfile(value: ProfileForm): components['schemas']['ProductionProfile'] | null {
  if (!value.confirmed || !value.equipment.trim() || !value.operator.trim() || !value.basis.trim() || !/^\d+$/.test(value.kerf) || !Number.isSafeInteger(Number(value.kerf))) return null;
  return {technology: 'guillotine_rectangular', equipment_ref: value.equipment.trim(), kerf_mm: Number(value.kerf), confirmed_by: value.operator.trim(), note: value.basis.trim()};
}

export function ProductionProfileFields({value, onChange, disabled = false}: {value: ProfileForm; onChange: (value: ProfileForm) => void; disabled?: boolean}) {
  return <fieldset disabled={disabled} className="stack"><legend>Подтверждённый производственный профиль</legend><p>Этот режим проверяет прямоугольные гильотинные резы. Он не является дополнительным правилом конкурсного раскроя. Оборудование и потери задаёт сотрудник, а не система.</p><div className="form-grid">
    <label>Оборудование или технологический профиль<input aria-label="Производство: оборудование" value={value.equipment} onChange={event => onChange({...value, equipment: event.target.value, confirmed: false})} /></label>
    <label>Ширина модельных потерь на рез, мм<input aria-label="Производство: потери на рез" inputMode="numeric" placeholder="Только подтверждённое значение" value={value.kerf} onChange={event => onChange({...value, kerf: event.target.value, confirmed: false})} /></label>
    <label>Кто проверил профиль<input aria-label="Производство: сотрудник" value={value.operator} onChange={event => onChange({...value, operator: event.target.value, confirmed: false})} /></label>
  </div><label>Основание технологии и потерь<textarea aria-label="Производство: основание" value={value.basis} onChange={event => onChange({...value, basis: event.target.value, confirmed: false})} /></label><p className="small">Конкурсный зазор 3 мм не подставляется в это поле. Ноль также требует явного подтверждения.</p><label><input type="checkbox" checked={value.confirmed} onChange={event => onChange({...value, confirmed: event.target.checked})} /> Я подтвердил оборудование, гильотинный режим и модель потерь</label></fieldset>;
}

export function ProductionProgramView({program, replay}: {program: Program; replay?: Replay | null}) {
  const nodes = [...new Set(['root', ...program.operations.flatMap(operation => [operation.input_node, operation.first_node, operation.second_node])])];
  const nodeName = (id: string) => id === 'root' ? 'Исходный кусок' : `Участок ${nodes.indexOf(id)}`;
  return <div className="stack"><StatusBadge tone={replay?.sequence_verified ? 'ok' : program.status === 'certified_sequence' ? 'info' : 'warn'}>{replay?.sequence_verified ? 'Последовательность независимо воспроизведена' : program.status === 'certified_sequence' ? 'Сохранённая программа; актуальность проверяется перед применением' : 'Последовательность для этой геометрии не подтверждена'}</StatusBadge>
    <p>Программа не подтверждает физическое выполнение. Координаты всех резов заданы в общей системе исходного куска от его нижнего левого угла.</p>
    {program.reasons_ru?.map((reason, index) => <p key={index}>{reason}</p>)}
    <TableWrap label="Последовательность резов"><table><thead><tr><th>№</th><th>Входной участок</th><th>Рез</th><th>Координата, мм</th><th>Результат</th></tr></thead><tbody>{program.operations.map((operation, index) => <tr key={index}><td>{index + 1}</td><td>{nodeName(operation.input_node)}</td><td>{operation.axis === 'x' ? 'Вертикальный' : 'Горизонтальный'}</td><td>{operation.coordinate_mm}</td><td>{nodeName(operation.first_node)} и {nodeName(operation.second_node)}</td></tr>)}</tbody></table></TableWrap>
    {!program.operations.length && <p>{program.status === 'certified_sequence' ? 'Резы не требуются для этой подтверждённой последовательности.' : 'Список исполнимых резов не найден.'}</p>}
    {replay && <><dl className="facts"><dt>Площадь исходного куска</dt><dd>{formatAreaM2(replay.parent_area_mm2, 6)}</dd><dt>Площадь деталей по программе</dt><dd>{formatAreaM2(replay.manufactured_physical_area_mm2, 6)}</dd><dt>Площадь плановых выходов</dt><dd>{formatAreaM2(replay.planned_offcut_area_mm2, 6)}</dd><dt>Модельная площадь потерь</dt><dd>{formatAreaM2(replay.modelled_kerf_area_mm2, 6)}</dd></dl><p>Плановые выходы ещё не являются доступным складом; фактические размеры, место и результат подтверждаются при исполнении.</p></>}
    <Details summary="Точные номера и хеш программы для поддержки"><p>{program.input_sha256}</p><pre className="pre">{JSON.stringify(program, null, 2)}</pre></Details>
  </div>;
}

export function PlanProductionPanel({dataset, plan, remnants}: {dataset: Dataset; plan: CutPlan; remnants: Remnant[]}) {
  const {client} = useApi(); const queries = useQueryClient(); const setActivePlan = useAppStore(state => state.setActivePlan);
  const used = new Set(plan.placements.filter(placement => placement.remnant_id !== 'NEW').map(placement => placement.remnant_id));
  const pieces = remnants.filter(remnant => used.has(remnant.remnant_id));
  const [pieceId, setPieceId] = useState(''); const [profileForm, setProfileForm] = useState<ProfileForm>(emptyProfile); const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [busy, setBusy] = useState(false); const [error, setError] = useState<unknown>(null); const [key, setKey] = useState(newIdempotencyKey);
  const profile = asProductionProfile(profileForm); const selectedId = pieceId || pieces[0]?.remnant_id;
  useEffect(() => {setPieceId(''); setEvidence(null); setKey(newIdempotencyKey());}, [plan.plan_id, plan.revision]);
  async function generate() {
    if (!profile || !selectedId) return; setBusy(true); setError(null);
    try {setEvidence(await client.post<Evidence>(`/plans/${encodeURIComponent(plan.plan_id)}/cut-program`, {dataset_id: dataset.dataset_id, plan_revision: plan.revision, remnant_id: selectedId, profile}));}
    catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  async function createAlternative() {
    if (!evidence?.alternative || dataset.mode !== 'workspace') return; setBusy(true); setError(null);
    try {const alternative = evidence.alternative; const changed = new Set(alternative.changed_part_ids);
      const value = await client.post<components['schemas']['DraftResult']>(`/plans/${encodeURIComponent(plan.plan_id)}/draft`, {dataset_id: dataset.dataset_id, base_revision: plan.revision, edits: alternative.placements.filter(placement => changed.has(placement.part_id)).map(placement => ({...placement, action: 'move'}))}, {idempotencyKey: key});
      setActivePlan(dataset.dataset_id, value.plan.plan_id); setKey(newIdempotencyKey()); await queries.invalidateQueries({queryKey: ['plans', dataset.dataset_id]}); await queries.invalidateQueries({queryKey: ['plan', dataset.dataset_id]});
      if (!value.validation.valid) throw new Error('Производственный черновик не прошёл доменную проверку. Откройте схему и проверьте замечания; действующий план не изменён.');
    } catch (caught) {setError(caught);} finally {setBusy(false);}
  }
  return <details className="details"><summary>Производственная последовательность выбранного плана</summary><Panel title="Проверка программы резов" subtitle="Проверяется отдельно от официальной геометрии и без записи фактического расхода."><div className="stack">
    <label>Используемый кусок для программы<select aria-label="Используемый кусок для программы" value={selectedId ?? ''} onChange={event => {setPieceId(event.target.value); setEvidence(null);}}><option value="">Выберите используемый кусок</option>{pieces.map(piece => <option key={piece.remnant_id} value={piece.remnant_id}>{piece.remnant_id} · {formatDims(piece.dimensions)} · {piece.location_raw}</option>)}</select></label>
    <ProductionProfileFields value={profileForm} onChange={value => {setProfileForm(value); setEvidence(null);}} />
    <Button busy={busy} disabled={!profile || !selectedId} onClick={generate}>Построить и независимо проверить программу</Button>
    {evidence && <><ProductionProgramView program={evidence.program} replay={evidence.replay} />{evidence.alternative && <section className="stack"><StatusBadge tone="warn">Отдельная производственная альтернатива, не действующий план</StatusBadge><p>{evidence.alternative.explanation_ru}</p><p>Изменённых деталей: {evidence.alternative.changed_part_ids.length}. Разница площади: {formatAreaM2(evidence.alternative.delta_covered_area_mm2 ?? 0, 6)}; целых заказов: {evidence.alternative.delta_fully_covered_orders ?? 0}; оценки материала: {formatMoney(evidence.alternative.delta_material_value_tg ?? '0')}.</p>
      <Details summary="Предложенные размещения производственного варианта">{evidence.alternative.placements.map(placement => <p key={placement.part_id}>{placement.part_id} · кусок {placement.remnant_id} · слева {placement.x_mm ?? '—'} мм, снизу {placement.y_mm ?? '—'} мм</p>)}</Details>
      {dataset.mode === 'workspace' && evidence.alternative.changed_part_ids.length > 0 && <Button busy={busy} onClick={createAlternative}>Создать проверяемый черновик производственной раскладки</Button>}
      <p>Черновик требует отдельной проверки и подтверждения плана. Действующий план и физическое исполнение не подменяются.</p></section>}</>}
    {error != null && <ErrorState error={error} />}
  </div></Panel></details>;
}
