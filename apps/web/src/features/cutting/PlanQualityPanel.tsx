import {useEffect, useRef, useState} from 'react';
import {useMutation, useQuery} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import {useApi} from '../../api/context';
import {formatAreaM2} from '../../lib/format';
import {Button, Details, ErrorState, StatusBadge} from '../../ui/kit';
import {newIdempotencyKey} from '../../api/client';
import {JobPanel} from '../shell/JobPanel';
import {TERMINAL, useJob} from '../shell/useJob';

type Quality = components['schemas']['QualityCertificateEvidence'];

export function PlanQualityPanel({datasetId, planId, revision, materialNames, inventoryVersion, inventoryChecking = false}: {datasetId: string; planId: string; revision: number; materialNames: Record<string, string>; inventoryVersion: string; inventoryChecking?: boolean}) {
  const {api, client} = useApi(); const [open, setOpen] = useState(false);
  const [proofBudget, setProofBudget] = useState(30);
  const [proofKey, setProofKey] = useState(newIdempotencyKey);
  const [proofTask, setProofTask] = useState<{jobId: string; scope: string} | null>(null);
  const proofScope = `${datasetId}:${planId}:${revision}`;
  const proofId = proofTask?.scope === proofScope ? proofTask.jobId : null;
  const proofJob = useJob(proofId);
  const lastRefreshed = useRef<string | null>(null);
  const tighten = useMutation({mutationFn: () => api.startQualityProof(planId,
    {dataset_id: datasetId, revision, budget_seconds: proofBudget}, proofKey),
    onSuccess: job => {setProofTask({jobId: job.job_id, scope: proofScope}); setProofKey(newIdempotencyKey());}});
  const path = `/plans/${encodeURIComponent(planId)}/quality-certificate`;
  const query = {dataset_id: datasetId, revision};
  const certificate = useQuery({queryKey: ['quality-certificate', datasetId, planId, revision, inventoryVersion], enabled: open && !inventoryChecking,
    staleTime: 0, refetchOnMount: 'always', refetchOnWindowFocus: true,
    queryFn: () => client.get<Quality>(path, {query, timeoutMs: 20_000})});
  const report = inventoryChecking || certificate.isFetching || certificate.isError ? undefined : certificate.data?.report;
  const refreshCertificate = certificate.refetch;
  useEffect(() => {
    if (proofId && proofJob.data?.state === 'completed' && lastRefreshed.current !== proofId) {
      lastRefreshed.current = proofId;
      void refreshCertificate();
    }
  }, [proofId, proofJob.data?.state, refreshCertificate]);
  const proofActive = Boolean(proofId && (!proofJob.data || !TERMINAL.includes(proofJob.data.state)));
  return <details className="details" onToggle={event => setOpen(event.currentTarget.open)}><summary>Проверяемая граница качества раскроя</summary>{open && <div className="stack">
    <p>Допустимый раскрой и математическая граница — разные результаты. Здесь проверяется только максимальная площадь деталей; целые заказы и стабильность требуют своих оснований.</p>
    <Button busy={certificate.isFetching} onClick={() => void certificate.refetch()}>Перепроверить текущий снимок</Button>
    <label>Бюджет фонового уточнения, секунд<input type="number" min={1} max={60} value={proofBudget} onChange={event => setProofBudget(Number(event.target.value))} /></label>
    <Button busy={tighten.isPending} disabled={inventoryChecking || proofActive || !Number.isInteger(proofBudget) || proofBudget < 1 || proofBudget > 60} onClick={() => tighten.mutate()}>Уточнить верхнюю границу в фоне</Button>
    <p className="small">Это отдельный явно ограниченный расчёт границы, а не новый раскрой. После завершения проверяется текущий снимок; допустимость плана и оптимальность не назначаются по ответу фонового задания.</p>
    {tighten.error && <ErrorState error={tighten.error} />}
    {proofId && <JobPanel jobId={proofId} title="Фоновое уточнение верхней границы" />}
    {(inventoryChecking || certificate.isFetching) && <p role="status">Склад или владелец могли измениться. Проверяем сертификат заново; прежнее подтверждение временно скрыто.</p>}
    {report && <><StatusBadge tone={report.certificate_verified ? 'ok' : 'warn'}>{report.certificate_verified ? 'Граница проверена независимым проверяющим' : 'Доказательство не принято'}</StatusBadge>
      <dl className="facts"><dt>Площадь допустимого плана</dt><dd>{report.feasible_area_mm2 == null ? 'На текущем снимке не подтверждена' : formatAreaM2(report.feasible_area_mm2, 6)}</dd><dt>Верхняя граница площади</dt><dd>≈ {formatAreaM2(report.upper_bound_numerator_mm2 / report.denominator, 6)}</dd><dt>Разрыв до границы</dt><dd>{report.absolute_gap_numerator_mm2 == null ? 'Не определён без допустимого плана' : `≈ ${formatAreaM2(report.absolute_gap_numerator_mm2 / report.denominator, 6)}`}</dd></dl>
      <p>{report.certified_area_optimal ? 'Оптимальность площади доказана для этого снимка и правил. Это не доказательство оптимальности других целей.' : 'Оптимальность плана не доказана. Граница не является найденной раскладкой.'}</p><p>{report.scope_ru}</p>
      <ul>{Object.entries(report.bound_by_material_numerator_mm2).map(([material, numerator]) => <li key={material}>{materialNames[material] ?? 'Материал без названия'}: верхняя граница ≈ {formatAreaM2(numerator / report.denominator, 6)}</li>)}</ul>
      <a className="btn btn-secondary" href={`/api/v1${path}?${new URLSearchParams({dataset_id: datasetId, revision: String(revision)})}`} download="quality-certificate.json">Скачать точный сертификат и отчёт</a>
      <Details summary="Хеши и область доказательства для поддержки"><p>Входы: {report.snapshot_sha256}</p><p>Цель: {report.objective}; направление: {report.direction}; этап: {report.lexicographic_stage}</p><p>На экране дробные площади округлены; точные целые числители и знаменатель сохранены в файле.</p></Details>
    </>}
    {certificate.error != null && <ErrorState error={certificate.error} onRetry={() => void certificate.refetch()} />}
  </div>}</details>;
}
