import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, FileCheck2, Play, ShieldAlert } from 'lucide-react';
import { useState } from 'react';
import { newIdempotencyKey } from '../../api/client';
import { useApi } from '../../api/context';
import type { Dataset, ExportResult, Job, RunModule, RunView } from '../../api/types';
import { formatDateTime, formatInt } from '../../lib/format';
import { href } from '../../state/router';
import { useAppStore } from '../../state/store';
import { Button, ConfirmDialog, Details, EmptyState, ErrorState, LoadingState, Panel, StatusBadge, TableWrap, type Tone } from '../../ui/kit';
import { MODE_LABEL } from '../shell/dataset';
import { JobPanel } from '../shell/JobPanel';
import { RequireDataset } from '../shell/RequireDataset';
import { TERMINAL, useJob } from '../shell/useJob';
import { PassportPanel } from './PassportPanel';
import { ReleaseCheckPanel } from './ReleaseCheckPanel';
import { ResumePanel } from './ResumePanel';
import { ReadmeFactsPanel } from './ReadmeFactsPanel';
import { errorAction, humanText, stageLabel } from '../../ui/human';

export function RunsPage() {
  return <RequireDataset>{dataset => <Runs dataset={dataset} key={dataset.dataset_id} />}</RequireDataset>;
}

const REQUIRED_INPUTS: { kind: string; label: string; origin: 'new' | 'original' }[] = [
  { kind: 'stock', label: 'Остатки', origin: 'new' },
  { kind: 'orders', label: 'Детали заказов', origin: 'new' },
  { kind: 'questions', label: 'Вопросы', origin: 'new' },
  { kind: 'applications', label: 'Заявки клиентов', origin: 'new' },
  { kind: 'dialogs', label: 'Диалоги', origin: 'new' },
  { kind: 'materials', label: 'Материалы', origin: 'original' },
  { kind: 'kb', label: 'База знаний', origin: 'original' },
];

const MODULES: { id: RunModule; label: string; output: string; keyless: string }[] = [
  { id: 'cutting', label: 'Раскрой', output: 'solution.csv', keyless: 'Площадь, допустимость и полнота проверяются локально' },
  { id: 'assistant', label: 'Ассистент', output: 'answers.csv', keyless: 'Точность неизвестна без эталонных ответов организаторов' },
  { id: 'crm', label: 'Отбор CRM', output: 'picks.csv', keyless: 'Точность отбора 25 заявок неизвестна без эталонных ответов' },
  { id: 'quality', label: 'Контроль диалогов', output: 'verdicts.csv', keyless: 'Точность неизвестна без эталонных ответов организаторов' },
  { id: 'cards', label: 'Карточки остатков', output: 'sale_cards.csv', keyless: 'зависят от финального раскроя и реестра' },
];

const RUN_STATUS: Record<RunView['status'], { label: string; tone: Tone }> = {
  running: { label: 'Выполняется', tone: 'pending' },
  completed: { label: 'Все запрошенные модули завершены', tone: 'ok' },
  partial: { label: 'Частично готово: часть модулей не завершена', tone: 'warn' },
  blocked: { label: 'Заблокировано: ни один модуль не завершен', tone: 'error' },
};

const MODULE_STATE: Record<string, { label: string; tone: Tone }> = {
  not_started: { label: 'Не запускался', tone: 'neutral' },
  queued: { label: 'В очереди', tone: 'pending' },
  running: { label: 'Выполняется', tone: 'pending' },
  completed: { label: 'Готово', tone: 'ok' },
  failed: { label: 'Ошибка', tone: 'error' },
  cancelled: { label: 'Остановлено', tone: 'warn' },
  interrupted: { label: 'Прервано', tone: 'warn' },
  blocked: { label: 'Заблокировано', tone: 'error' },
};

function Runs({ dataset }: { dataset: Dataset }) {
  const { api } = useApi();
  const queryClient = useQueryClient();
  const lastRun = useAppStore(state => state.lastRunIds[dataset.dataset_id]);
  const setLastRun = useAppStore(state => state.setLastRun);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const saved = useQuery({ queryKey: ['saved-runs', dataset.dataset_id], staleTime: 0,
    queryFn: ({ signal }) => api.listRuns(dataset.dataset_id, signal),
    refetchInterval: query => query.state.data?.runs.some(item => item.status === 'running') ? 2_000 : false });
  const summaries = saved.data?.dataset_id === dataset.dataset_id ? saved.data.runs : [];
  const lastAccepted = summaries.find(item => item.accepted_export_id);
  const [modules, setModules] = useState<RunModule[]>(MODULES.map(module => module.id));
  const [jobId, setJobId] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [budget, setBudget] = useState(900);
  const [exportReserve, setExportReserve] = useState(60);
  const [runKey, setRunKey] = useState(newIdempotencyKey);
  const [aiProfile, setAiProfile] = useState<'direct' | 'judge_gateway' | 'local_limited'>('local_limited');
  const [solverProfile, setSolverProfile] = useState<'quick' | 'extended'>('extended');
  const [solverSeconds, setSolverSeconds] = useState(600);
  const [registryVersion, setRegistryVersion] = useState('');
  const registries = useQuery({queryKey: ['buyer-registries', dataset.dataset_id], queryFn: ({signal}) => api.listBuyerRegistries(dataset.dataset_id, signal)});
  const verifiedRegistries = (registries.data ?? []).filter(registry => registry.status === 'verified');
  const latestRegistry = [...verifiedRegistries].sort((a, b) => String(a.created_at ?? '').localeCompare(String(b.created_at ?? ''))).at(-1);
  const selectedRegistry = verifiedRegistries.find(registry => registry.version === registryVersion)?.version ?? latestRegistry?.version;
  const needsRegistry = modules.includes('cards') && !selectedRegistry;
  const present = new Set(Object.keys(dataset.source_hashes));
  const missingInputs = REQUIRED_INPUTS.filter(input => !present.has(input.kind));

  const start = useMutation({
    mutationFn: () =>
      api.createRun(
        { dataset_id: dataset.dataset_id, modules, config_version: 'contest-v1', solver_config: { profile: solverProfile, seed: 42, time_limit_seconds: solverSeconds, workers: 1, minimum_free_remnants: 5 }, ai_profile: aiProfile, buyer_registry_version: selectedRegistry, total_budget_seconds: budget, export_reserve_seconds: exportReserve },
        runKey,
      ),
    onSuccess: job => {
      setJobId(job.job_id);
      if (job.run_id) { setLastRun(dataset.dataset_id, job.run_id); setSelectedRunId(job.run_id); }
      void queryClient.invalidateQueries({ queryKey: ['saved-runs', dataset.dataset_id] });
      setConfirm(false);
      setRunKey(newIdempotencyKey());
    },
  });
  const job = useJob(jobId);
  // Browser storage is a preference only. Existing IDs must belong to this DB/dataset.
  const remembered = summaries.find(item => item.run_id === lastRun);
  const selected = summaries.find(item => item.run_id === selectedRunId);
  const newRun = selectedRunId && start.data?.run_id === selectedRunId ? selectedRunId : null;
  const runId = selected?.run_id ?? newRun ?? remembered?.run_id ?? lastAccepted?.run_id ?? summaries[0]?.run_id ?? null;
  const run = useQuery({
    queryKey: ['run', runId],
    enabled: Boolean(runId),
    queryFn: ({ signal }) => api.getRun(runId as string, signal),
    refetchInterval: query => (query.state.data && query.state.data.status !== 'running' ? false : 2_000),
  });
  const downloadRunId = typeof run.data?.manifest.accepted_export_id === 'string' ? runId : lastAccepted?.run_id;
  const downloadExportId = typeof run.data?.manifest.accepted_export_id === 'string' ? run.data.manifest.accepted_export_id : lastAccepted?.accepted_export_id;
  const improvementState = run.data?.budget?.improvement_job_state;
  const baselineKept = run.data?.status === 'completed' && typeof run.data.manifest.accepted_export_id === 'string'
    && run.data.budget?.improvement_selected === false
    && (improvementState === 'completed' || improvementState === 'failed' || improvementState === 'cancelled' || improvementState === 'interrupted');

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <p className="eyebrow">Прогоны</p>
          <h1>Конкурсный запуск: пять входов → проверка → пять файлов</h1>
          <p className="lead">Один неизменный снимок, независимые модули, собственная проверка и проверка по правилам организаторов. Неизвестные результаты не изображаются готовыми.</p>
        </div>
      </header>

      <Panel title="Сохранённые прогоны" subtitle="Приложение находит результаты в базе выбранного набора, в том числе после перезапуска или восстановления копии.">
        {saved.isLoading && <LoadingState label="Ищем сохранённые прогоны…" />}
        {saved.error && <ErrorState error={saved.error} onRetry={() => void saved.refetch()} />}
        {saved.isSuccess && summaries.length === 0 && <p>В выбранном наборе сохранённых прогонов пока нет.</p>}
        {summaries.length > 0 && <label>Сохранённый прогон<select aria-label="Сохранённый прогон" value={runId ?? ''} onChange={event => {
          setSelectedRunId(event.target.value); setLastRun(dataset.dataset_id, event.target.value); setJobId(null);
        }}>{summaries.map((item, index) => <option key={item.run_id} value={item.run_id}>{index + 1}. {formatDateTime(item.created_at)} · {item.accepted_export_id ? 'Полный комплект сохранён' : `${RUN_STATUS[item.status].label} · полного комплекта нет`}</option>)}</select></label>}
        <Button variant="ghost" busy={saved.isFetching} onClick={() => void saved.refetch()}>Обновить список прогонов</Button>
        {runId && <Details summary="Ссылка на выбранный прогон для поддержки"><p>{runId}</p></Details>}
      </Panel>
      {downloadRunId && downloadExportId && <AcceptedResultPanel runId={downloadRunId} acceptedExportId={downloadExportId} previous={downloadRunId !== runId} />}

      <ol className="flow" aria-label="Этапы прогона">
        <li className={missingInputs.length ? 'warn' : 'done'}>1. Входы</li>
        <li className={jobId || runId ? 'done' : ''}>2. Запуск модулей</li>
        <li className={run.data ? 'done' : ''}>3. Готовность и проверка</li>
        <li className={run.data?.status === 'completed' || run.data?.status === 'partial' ? 'current' : ''}>4. Скачивание</li>
      </ol>

      <Panel title="1. Входные данные" subtitle={`Набор: ${dataset.name} · ${MODE_LABEL[dataset.mode]}`}>
        {dataset.mode === 'workspace' && (
          <div className="state state-warn">
            <ShieldAlert size={18} aria-hidden="true" />
            <div>
              <strong>Выбрана рабочая копия</strong>
              <p>
                Для прогона выберите исходный или конкурсный снимок в списке наборов. Рабочие изменения не подменяют конкурсные входы.{' '}
                <a href={href('settings', 'data')}>Перейти к импорту</a>
              </p>
            </div>
          </div>
        )}
        <TableWrap label="Входные файлы прогона">
          <table className="table compact">
            <thead>
              <tr>
                <th scope="col">Вход</th>
                <th scope="col">Происхождение</th>
                <th scope="col">Строк</th>
                <th scope="col">Сведения о файле</th>
                <th scope="col">Состояние</th>
              </tr>
            </thead>
            <tbody>
              {REQUIRED_INPUTS.map(input => (
                <tr key={input.kind}>
                  <td>{input.label}</td>
                  <td>{input.origin === 'new' ? 'новый вход' : 'исходный файл организаторов'}</td>
                  <td className="num">{dataset.row_counts[input.kind] !== undefined ? formatInt(dataset.row_counts[input.kind]) : '—'}</td>
                  <td><Details summary="Для поддержки"><p>Тип источника: {input.kind}</p><p>Контрольная сумма: {dataset.source_hashes[input.kind] ?? 'файл отсутствует'}</p></Details></td>
                  <td>{present.has(input.kind) ? <StatusBadge tone="ok">есть</StatusBadge> : <StatusBadge tone="error">отсутствует</StatusBadge>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableWrap>
      </Panel>

      <Panel title="2. Модули" subtitle="Модули выполняются независимо: сбой одного не стирает готовые результаты других.">
        <fieldset className="fieldset">
          <legend>Что запустить</legend>
          <div className="module-grid">
            {MODULES.map(module => (
              <label key={module.id} className="check module-option">
                <input
                  type="checkbox"
                  checked={modules.includes(module.id)}
                  onChange={event => setModules(current => (event.target.checked ? [...current, module.id] : current.filter(item => item !== module.id)))}
                />
                <span>
                  <b>{module.label}</b> → <span className="mono">{module.output}</span>
                  <small>{module.keyless}</small>
                </span>
              </label>
            ))}
          </div>
        </fieldset>
        <label className="inline-field">
          AI-профиль прогона
          <select value={aiProfile} onChange={event => setAiProfile(event.target.value as typeof aiProfile)}>
            <option value="direct">Прямой проверенный ключ команды</option>
            <option value="judge_gateway">Шлюз жюри</option>
            <option value="local_limited">Только локальный режим (ассистент может быть неполным)</option>
          </select>
        </label>
        <label>Проверенный реестр покупателей прогона<select aria-label="Проверенный реестр покупателей прогона" value={selectedRegistry ?? ''} onChange={event => {setRegistryVersion(event.target.value); setRunKey(newIdempotencyKey());}}><option value="">Выберите проверенный реестр</option>{verifiedRegistries.map((registry, index) => <option key={registry.version} value={registry.version}>Реестр {index + 1} · {typeof registry.created_at === 'string' ? formatDateTime(registry.created_at) : 'дата не записана'}</option>)}</select></label>
        {needsRegistry && <p className="text-warn">Для пяти карточек нужен закреплённый проверенный реестр. <a href={href('sales')}>Загрузить список организаций и источники</a>.</p>}
        {registries.error != null && <ErrorState error={registries.error} onRetry={() => void registries.refetch()} />}
        <div className="form-row"><label>Профиль раскроя прогона<select aria-label="Профиль раскроя прогона" value={solverProfile} onChange={event => {const profile = event.target.value as typeof solverProfile; setSolverProfile(profile); setSolverSeconds(profile === 'quick' ? 5 : 600); setRunKey(newIdempotencyKey());}}><option value="extended">Расширенный поиск для итогового результата</option><option value="quick">Быстрая проверка полного маршрута</option></select></label><label>Лимит поиска раскроя, секунд<input type="number" min="1" value={solverSeconds} onChange={event => {setSolverSeconds(Number(event.target.value)); setRunKey(newIdempotencyKey());}} /></label></div>
        <div className="form-row"><label>Общий бюджет, секунд<input type="number" min={60} max={7200} value={budget} onChange={e => setBudget(Number(e.target.value))} /></label><label>Резерв на проверку и экспорт, секунд<input type="number" min={10} max={budget - 1} value={exportReserve} onChange={e => setExportReserve(Number(e.target.value))} /></label></div>
        <p className="small muted">Сначала сохраняется полный допустимый комплект, затем оставшееся время используется для улучшений.</p>
        <div className="row">
          <Button variant="primary" icon={<Play size={14} aria-hidden="true" />} disabled={!modules.length || missingInputs.length > 0 || dataset.mode === 'workspace' || needsRegistry || solverSeconds < 1 || !Number.isInteger(solverSeconds)} onClick={() => setConfirm(true)}>
            Запустить прогон
          </Button>
          {missingInputs.length > 0 && <small className="text-warn">Не хватает входов: {missingInputs.map(input => input.label).join(', ')}</small>}
        </div>
        {jobId && <JobPanel jobId={jobId} title="Задание прогона" />}
      </Panel>

      <Panel title="3. Готовность и проверка">
        {!runId && saved.isSuccess && <EmptyState title="Прогон еще не запускался" />}
        {runId && run.isLoading && <LoadingState label="Получаем состояние прогона…" />}
        {run.isError && <ErrorState error={run.error} onRetry={() => run.refetch()} context="Прогон" />}
        {run.data && <RunStatus run={run.data} />}
        {baselineKept && <p className="small text-warn" role="status">
          {run.data?.budget?.improvement_error_code === 'RUN_WORK_BUDGET_EXCEEDED'
            ? 'Расширенный поиск остановлен по лимиту времени.'
            : improvementState === 'failed' ? 'Расширенный поиск завершился с ошибкой.' : improvementState === 'completed' ? 'Расширенный поиск завершён.' : 'Расширенный поиск прерван.'}
          {' '}Для скачивания сохранён ранее принятый результат.
        </p>}
        {run.data?.budget && <p className="small">Осталось на весь прогон: {typeof run.data.budget.remaining_seconds === 'number' ? `${Math.ceil(run.data.budget.remaining_seconds)} с` : 'уточняется'}. Резерв на проверку и экспорт: {String(run.data.budget.export_reserve_seconds ?? 'уточняется')} с.</p>}
        {runId && <PassportPanel datasetId={dataset.dataset_id} runId={runId} />}
        {runId && <ReleaseCheckPanel runId={runId} />}
        {runId && run.data && <ResumePanel run={run.data} runId={runId} />}
      </Panel>

      {run.data && runId && (TERMINAL.includes(job.data?.state ?? 'completed') || !jobId) && <ExportPanel run={run.data} runId={runId} />}
      {run.data && runId && <ReadmeFactsPanel key={runId} runId={runId} running={run.data.status === 'running'} />}

      <ConfirmDialog
        open={confirm}
        onOpenChange={value => {
          setConfirm(value);
          if (!value) start.reset();
        }}
        title="Запустить конкурсный прогон"
        action="Будет создан неизменный прогон из выбранного снимка. Изменения рабочих копий в него не попадают."
        affected={[
          { label: 'Набор', value: `${dataset.name} (${MODE_LABEL[dataset.mode]})` },
          { label: 'Модули', value: modules.map(id => MODULES.find(module => module.id === id)?.label).join(', ') },
          { label: 'Поиск раскроя', value: `${solverProfile === 'quick' ? 'Быстрая проверка маршрута' : 'Расширенный поиск'}; не более ${solverSeconds} секунд в пределах общего бюджета; один поток` },
          { label: 'Реестр покупателей', value: selectedRegistry ? 'Выбранная проверенная версия, закрепляется в прогоне' : 'Не выбран' },
          { label: 'Доступ к ИИ', value: ({ direct: 'Ключ команды', judge_gateway: 'Шлюз жюри', local_limited: 'Локальный режим' })[aiProfile] },
        ]}
        confirmLabel="Запустить"
        onConfirm={() => start.mutate()}
        busy={start.isPending}
        error={start.error}
      />
    </div>
  );
}

function AcceptedResultPanel({ runId, acceptedExportId, previous }: { runId: string; acceptedExportId: string; previous: boolean }) {
  const { client } = useApi();
  const delivery = useQuery({ queryKey: ['accepted-delivery', runId, acceptedExportId], staleTime: 0,
    retry: false,
    queryFn: () => client.get<{ archive_url: string; registry_url: string | null; manifest_url: string;
      actual_solver: Record<string, unknown>; requested_solver: Record<string, unknown>; files: Record<string, string> }>(`/runs/${encodeURIComponent(runId)}/accepted-result`) });
  const mode = (value: unknown) => value === 'quick' ? 'быстрая проверка' : value === 'extended' ? 'расширенный поиск' : 'отдельная конфигурация';
  return <Panel title={previous ? 'Предыдущий принятый результат' : 'Готовый принятый результат'} subtitle="Проверяется целостность сохранённых байтов. Частичный или новый прогон не скрывает прежний полный комплект. Скачивание не запускает пересчёт.">
    {delivery.isLoading && <LoadingState label="Проверяем сохранённые файлы…" />}
    {delivery.error && <ErrorState error={delivery.error} onRetry={() => void delivery.refetch()} />}
    {delivery.data && !delivery.isError && !delivery.isFetching && <div className="stack"><StatusBadge tone="ok">Полный комплект сохранён</StatusBadge>
      <a className="btn btn-primary" href={delivery.data.archive_url} download><Download size={14} aria-hidden="true" />Скачать готовый результат</a>
      <p className="small">Фактический поиск принятого решения: {mode(delivery.data.actual_solver.profile)}, лимит {String(delivery.data.actual_solver.time_limit_seconds ?? 'не записан')} с. Запрошено для прогона: {mode(delivery.data.requested_solver.profile)}, {String(delivery.data.requested_solver.time_limit_seconds ?? 'не записан')} с.</p>
      <div className="row wrap">{delivery.data.registry_url && <a href={delivery.data.registry_url} download="buyers_top50.csv">Реестр покупателей отдельно</a>}<a href={delivery.data.manifest_url} download="manifest.json">Паспорт и контрольные суммы</a></div>
      <Details summary="Скачать отдельные результаты"><ul>{Object.entries(delivery.data.files).filter(([name]) => !['manifest.json', 'buyers_top50.csv'].includes(name)).map(([name, url]) => <li key={name}><a href={url} download={name}>{name}</a></li>)}</ul></Details>
    </div>}
  </Panel>;
}

function RunStatus({ run }: { run: RunView }) {
  const status = RUN_STATUS[run.status];
  const requested = (run.manifest.modules as RunModule[] | undefined) ?? MODULES.map(module => module.id);
  const jobOf = (module: RunModule): Job | undefined => run.jobs.find(job => job.kind === module);
  /** Pro's Job DTO has no `kind` yet (requested): fall back to missing_modules, which the run view reports authoritatively. */
  const stateOf = (module: RunModule): string => {
    const job = jobOf(module);
    if (job) return job.state;
    if (!run.missing_modules.includes(module)) return 'completed';
    return run.status === 'running' ? 'running' : 'failed';
  };
  return (
    <div className="stack">
      <div className="row wrap">
        <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
        <StatusBadge tone="neutral">Официальные баллы ассистента, отбора заявок и диалогов неизвестны без эталонных ответов организаторов</StatusBadge>
      </div>
      {run.missing_modules.length > 0 && run.status !== 'running' && (
        <p className="small text-warn">Не завершены: {run.missing_modules.map(id => MODULES.find(module => module.id === id)?.label ?? 'неизвестный модуль — требуется проверка').join(', ')}. Готовые части доступны с частичным статусом; чужие ответы не подставляются.</p>
      )}
      <TableWrap label="Модули прогона">
        <table className="table">
          <thead>
            <tr>
              <th scope="col">Модуль</th>
              <th scope="col">Состояние</th>
              <th scope="col">Этап</th>
              <th scope="col">Файл</th>
              <th scope="col">Что проверяется</th>
              <th scope="col">Ошибка</th>
            </tr>
          </thead>
          <tbody>
            {MODULES.filter(module => requested.includes(module.id)).map(module => {
              const job = jobOf(module.id);
              const state = MODULE_STATE[stateOf(module.id)] ?? MODULE_STATE.not_started;
              return (
                <tr key={module.id}>
                  <td>{module.label}</td>
                  <td>
                    <StatusBadge tone={state.tone}>{state.label}</StatusBadge>
                  </td>
                  <td className="small">{job ? stageLabel(job.stage) : '—'}</td>
                  <td className="mono">{module.output}</td>
                  <td className="small">{module.keyless}</td>
                  <td className="small">{errorAction(job?.error_code)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </TableWrap>
      <Details summary="Технические сведения о запуске для поддержки">
        <pre className="pre small">{JSON.stringify(run.manifest, null, 2)}</pre>
      </Details>
    </div>
  );
}

function ExportPanel({ run, runId }: { run: RunView; runId: string }) {
  const { api } = useApi();
  const [key, setKey] = useState(newIdempotencyKey);
  const [open, setOpen] = useState(false);
  const exportRun = useMutation({
    mutationFn: () => api.exportRun(runId, key),
    onSuccess: () => {
      setOpen(false);
      setKey(newIdempotencyKey());
    },
  });
  const result: ExportResult | undefined = exportRun.data;
  const downloadable = (value: string) => /^(\/|https?:|blob:)/.test(value);
  return (
    <Panel title="4. Скачать результаты" subtitle="Все файлы относятся к одному прогону. Файл реестра покупателей помещается в корень сдачи, отдельно от папки результатов.">
      <div className="row">
        <Button variant="primary" icon={<FileCheck2 size={14} aria-hidden="true" />} onClick={() => setOpen(true)} disabled={run.status === 'running'}>
          Проверить и подготовить файлы
        </Button>
      </div>
      {exportRun.error && <ErrorState error={exportRun.error} onRetry={() => exportRun.mutate()} context="Экспорт" />}
      {result && (
        <div className="stack">
          <StatusBadge tone={result.status === 'ready' ? 'ok' : result.status === 'partial' ? 'warn' : 'error'}>
            {result.status === 'ready' ? 'Пакет готов: результаты одного прогона прошли проверки' : result.status === 'partial' ? 'Частичный пакет — не выдавайте за полный' : 'Экспорт заблокирован'}
          </StatusBadge>
          {result.errors.length > 0 && (
            <ul className="plain small text-error">
              {result.errors.map((error, index) => (
                <li key={index}>{humanText(error, 'Файл не прошёл проверку. Посмотрите подробности и повторите подготовку.')}<Details summary="Подробности проверки для поддержки"><p>{error}</p></Details></li>
              ))}
            </ul>
          )}
          <ul className="downloads">
            {Object.entries(result.files).map(([name, target]) => (
              <li key={name}>
                <span className="mono">{name}</span>
                {downloadable(target) ? (
                  <a className="btn btn-secondary" href={target.startsWith('/') && !target.startsWith('/api/') ? `/api/v1${target}` : target} download={name}>
                    <Download size={14} aria-hidden="true" /> <span>Скачать</span>
                  </a>
                ) : (
                  <span className="small muted">Скачивание пока недоступно<Details summary="Путь файла для поддержки"><span>{target}</span></Details></span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
      <ConfirmDialog
        open={open}
        onOpenChange={value => {
          setOpen(value);
          if (!value) exportRun.reset();
        }}
        title="Подготовить файлы прогона"
        action="Приложение подготовит файлы, проверит заголовки, номера записей и числа по правилам организаторов. Готовые файлы будут доступны после успешной проверки."
        affected={[
          { label: 'Сведения для поддержки', value: <Details summary="Номер прогона"><span className="mono">{runId}</span></Details> },
          { label: 'Статус прогона', value: RUN_STATUS[run.status].label },
        ]}
        confirmLabel="Проверить и подготовить"
        onConfirm={() => exportRun.mutate()}
        busy={exportRun.isPending}
        error={exportRun.error}
      />
    </Panel>
  );
}
