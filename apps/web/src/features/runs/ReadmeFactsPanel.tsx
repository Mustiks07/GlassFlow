import {useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import {useApi} from '../../api/context';
import {asApiError} from '../../api/errors';
import {formatInt, formatMoney} from '../../lib/format';
import {Button, Details, ErrorState, Panel, StatusBadge} from '../../ui/kit';

const count = (value: number | undefined) => value == null ? 'Не передано' : formatInt(value);

export function ReadmeFactsPanel({runId, running}: {runId: string; running: boolean}) {
  const {client} = useApi(); const [copied, setCopied] = useState(false); const [copyError, setCopyError] = useState(false);
  const facts = useQuery({queryKey: ['public-run-facts', runId], enabled: false, retry: false, queryFn: () => client.get<components['schemas']['PublicRunFacts']>(`/runs/${encodeURIComponent(runId)}/public-facts`)});
  async function copy() {
    if (!facts.data) return;
    try {await navigator.clipboard.writeText(facts.data.readme_summary); setCopied(true); setCopyError(false);} catch {setCopied(false); setCopyError(true);}
  }
  return <Panel title="Проверенные числа для README" subtitle="Числа заново проверяются по исходным CSV и принятому решению выбранного прогона."><div className="stack">
    <Button busy={facts.isFetching} onClick={() => {setCopied(false); void facts.refetch();}}>Получить проверенные числа для README</Button>
    {running && <p className="small">Поиск продолжается. Числа берутся из последнего полного принятого комплекта.</p>}
    {!facts.data && <p>Сначала сохраните полный проверенный комплект.</p>}
    {facts.data && <><StatusBadge tone="ok">Числа и смысл оценки проверены</StatusBadge><p>Режим: {facts.data.solver_config.profile === 'quick' ? 'быстрая проверка маршрута' : facts.data.solver_config.profile === 'extended' ? 'расширенный поиск' : 'отдельная конфигурация прогона'}; лимит поиска {typeof facts.data.solver_config.time_limit_seconds === 'number' ? `${facts.data.solver_config.time_limit_seconds} с` : 'не передан'}. Сравнивайте результаты только при одинаковых входах и бюджете.</p><dl className="facts"><dt>Покрытие площади</dt><dd>{facts.data.cutting.coverage_percent?.replace('.', ',')}%</dd><dt>Деталей из исходных остатков</dt><dd>{count(facts.data.cutting.covered_parts)} из {count(facts.data.cutting.total_parts)}</dd><dt>Целых заказов</dt><dd>{count(facts.data.cutting.fully_covered_orders)} из {count(facts.data.cutting.total_orders)}</dd><dt>Свободных исходных кусков</dt><dd>{count(facts.data.cutting.free_original_remnants)}</dd><dt>Оценка замещения материала</dt><dd>{formatMoney(facts.data.cutting.replacement_value_tg)}</dd></dl><p>Это оценка замещения нового материала, не прибыль и не подтверждённые продажи. Открытый или репетиционный прогон не является официальной закрытой приёмкой.</p>
      <div className="row wrap"><Button onClick={copy}>Скопировать проверенный блок для README</Button><a className="btn btn-secondary" download="README-verified-facts.txt" href={`data:text/plain;charset=utf-8,${encodeURIComponent(facts.data.readme_summary)}`}>Скачать текст для README</a></div>
      {copied && <StatusBadge tone="ok">Блок скопирован целиком, включая служебные метки проверки</StatusBadge>}{copyError && <p role="alert">Браузер не разрешил копирование. Скачайте текст для README — он содержит тот же полный блок.</p>}
      <Details summary="Точный блок и версии для проверки"><p>Служебные HTML-метки нужны проверке комплекта; не удаляйте их при вставке.</p><pre className="pre">{facts.data.readme_summary}</pre><p>Номер прогона: {facts.data.run_id}</p><p>Хеш фактов: {facts.data.facts_hash}</p></Details>
    </>}
    {facts.error != null && asApiError(facts.error).status !== 409 && <ErrorState error={facts.error} onRetry={() => void facts.refetch()} />}
    {facts.error != null && asApiError(facts.error).status === 409 && <Details summary="Причина недоступности для поддержки"><ErrorState error={facts.error} /></Details>}
  </div></Panel>;
}
