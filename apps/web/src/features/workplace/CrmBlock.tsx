import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useApi } from '../../api/context';
import type { Dataset, Quote, Ranking } from '../../api/types';
import { useAppStore, useReminderDraft } from '../../state/store';
import { Button, Details, EmptyState, ErrorState, LoadingState, Panel } from '../../ui/kit';
import { ReminderEditor } from '../clients/ReminderEditor';
import { groupByClient, useRanking } from '../clients/ranking';
import { href } from '../../state/router';

/**
 * After a calculation, suggest past clients from the server ranking. CRM data has no
 * exact sizes or material_id, so a match is a possible interest, not a proven need.
 * The manager explicitly chooses the recipient; the quote's customer is not changed.
 */
export function CrmBlock({ dataset, quote }: { dataset: Dataset; quote: Quote | null }) {
  const { client } = useApi();
  const [general, setGeneral] = useState(false);
  const globalRanking = useRanking(dataset.dataset_id, 'reference', general);
  const subjectRanking = useQuery({ queryKey: ['subject-ranking', dataset.dataset_id, quote?.quote_id, quote?.revision],
    enabled: Boolean(quote && !general), staleTime: 0,
    queryFn: () => client.post<Ranking & { product_group: string | null; group_basis: string; no_evidence_reason: string | null }>('/crm/subject-rank',
      { dataset_id: dataset.dataset_id, quote_id: quote!.quote_id, quote_revision: quote!.revision }) });
  const ranking = general ? globalRanking : subjectRanking;
  const draft = useReminderDraft(dataset.dataset_id);
  const update = useAppStore(state => state.updateReminderDraft);
  const [showAll, setShowAll] = useState(false);
  const groups = ranking.data ? groupByClient(ranking.data) : [];
  const visible = showAll ? groups : groups.slice(0, 5);
  const selected = groups.find(group => group.client_id === draft.recipientClientId);

  return (
    <Panel
      title="Кому показать этот расчёт"
      subtitle="Прошлые обращения по товарной группе расчёта. Потребность и размеры нужно уточнить у адресата."
      actions={
        <a className="link-btn" href={href('clients')}>
          Вся очередь
        </a>
      }
    >
      {!quote && !general && <p>Сначала сохраните расчёт. Появятся адресаты с историей именно по его товарной группе.</p>}
      {!general && subjectRanking.data && <p className="small">{subjectRanking.data.group_basis}{subjectRanking.data.no_evidence_reason && ` ${subjectRanking.data.no_evidence_reason}`}</p>}
      <Button variant="ghost" onClick={() => setGeneral(value => !value)}>{general ? 'Вернуться к адресатам этого расчёта' : 'Отдельно открыть общий приоритет клиентов'}</Button>
      {general && <p className="small text-warn">Общий приоритет повторного обращения. Соответствие этому расчёту не подтверждено.</p>}
      {ranking.isLoading && <LoadingState label="Получаем очередь клиентов…" />}
      {ranking.isError && <ErrorState error={ranking.error} onRetry={() => ranking.refetch()} context="CRM" />}
      {ranking.data && groups.length === 0 && <EmptyState title="Очередь пуста" />}
      {groups.length > 0 && (
        <ul className="client-picks" aria-label="Возможные адресаты">
          {visible.map(group => (
            <li key={group.client_id}>
              <label className={`candidate${draft.recipientClientId === group.client_id ? ' selected' : ''}`}>
                <input
                  type="radio"
                  name="crm-recipient"
                  checked={draft.recipientClientId === group.client_id}
                  onChange={() =>
                    update(dataset.dataset_id, {
                      recipientClientId: group.client_id,
                      sourceAppIds: group.apps.map(app => app.app_id),
                      ...(quote ? { subjectType: 'quote_example', subjectRef: quote.quote_id, subjectVersion: String(quote.revision) } : {}),
                    })
                  }
                />
                <span>
                  <strong className="mono">{group.client_id}</strong> · место {group.best_rank} · заявки {group.apps.map(app => app.app_id).join(', ')}
                  <br />
                  <span className="small muted">{group.apps[0]?.reasons.slice(0, 2).join('; ')}</span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      )}
      {groups.length > 5 && (
        <button className="link-btn" onClick={() => setShowAll(value => !value)}>
          {showAll ? 'Свернуть' : `Показать всех (${groups.length})`}
        </button>
      )}
      {ranking.data && (
        <Details summary="Создать локальное напоминание">
          <ReminderEditor
            dataset={dataset}
            candidateApps={selected?.apps.map(app => app.app_id) ?? []}
            customerId={quote?.customer_id ?? null}
            presetSubject={quote ? { type: 'quote_example', ref: quote.quote_id, version: quote.revision } : null}
          />
        </Details>
      )}
    </Panel>
  );
}
