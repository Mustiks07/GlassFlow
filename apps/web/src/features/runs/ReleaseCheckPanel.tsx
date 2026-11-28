import { useState } from 'react';
import type { components } from '../../../../../packages/contracts/schema';
import { useApi } from '../../api/context';
import { Button, Details, ErrorState } from '../../ui/kit';

type ReleaseSource = { role: 'open' | 'contest'; scope: 'open' | 'rehearsal' | 'official_closed'; run_id: string; export_id: string; status: 'ready' | 'missing' | 'mismatch' };
type Check = components['schemas']['ReleaseCheck'] & { sources?: ReleaseSource[]; descriptor?: unknown };
const LABEL = { ready: 'Готово', missing: 'Не хватает', mismatch: 'Не совпадает', needs_review: 'Нужна проверка' };
export function ReleaseCheckPanel({ runId }: { runId: string }) {
  const { client } = useApi();
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<Check | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  async function check() {
    if (!file) return; setBusy(true); setError(null);
    try { const form = new FormData(); form.append('file', file); setResult((await client.request<Check>('POST', `/runs/${runId}/release-check`, { form })).data); }
    catch (e) { setError(e); } finally { setBusy(false); }
  }
  return <details><summary>Проверить готовность конкурсного комплекта</summary><div className="stack"><p>Выберите ZIP сдачи до 64 МБ, без Windows-сборки; до 200 МБ после распаковки. Экономика и примеры сверяются с открытым условным месяцем, пять конкурсных CSV — с отдельным конкурсным источником, закреплённым в паспорте поставки.</p><label>Архив конкурсного комплекта<input type="file" accept=".zip,application/zip" onChange={e => { setFile(e.target.files?.[0] ?? null); setResult(null); }} /></label><Button busy={busy} disabled={!file} onClick={check}>Проверить файлы, числа и версии</Button>{result && <div role="status"><strong>{result.files_coherent ? 'Файлы согласованы; внешняя приёмка остаётся отдельно' : 'Комплект требует доработки'}</strong>
    {result.sources && result.sources.length > 0 && <ul aria-label="Независимые источники поставки">{result.sources.map(source => <li key={source.role}><b>{source.role === 'open' ? 'Открытый условный месяц' : 'Конкурсные результаты'}: {LABEL[source.status]}</b> · {source.scope === 'official_closed' ? 'официальный закрытый источник' : source.scope === 'rehearsal' ? 'учебная репетиция' : 'открытый источник'}<Details summary="Версии источника для поддержки"><p>Прогон: {source.run_id}</p><p>Экспорт: {source.export_id}</p></Details></li>)}</ul>}
    <ul>{result.items.map(item => <li key={item.name}><b>{item.name}: {LABEL[item.status]}</b> — {item.message}</li>)}</ul>
    {result.descriptor != null && <Details summary="Технический паспорт поставки"><pre className="pre">{JSON.stringify(result.descriptor, null, 2)}</pre></Details>}
  </div>}{error != null && <ErrorState error={error} />}</div></details>;
}
