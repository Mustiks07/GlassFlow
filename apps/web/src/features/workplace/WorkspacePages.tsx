import { useQuery } from '@tanstack/react-query';
import { FileText } from 'lucide-react';
import { useApi } from '../../api/context';
import type { Dataset } from '../../api/types';
import { useQuoteDraft } from '../../state/store';
import { RequireDataset } from '../shell/RequireDataset';
import { BasketPanel } from './BasketPanel';
import { OrderFlowPanel } from './OrderFlowPanel';
import { EconomicsPanel } from './EconomicsPanel';
import { ErrorState, LoadingState, StaleNotice } from '../../ui/kit';
import { buildRequest, sameInputs } from './QuotePanel';
import { kbVersionOf } from '../shell/dataset';
import { href } from '../../state/router';

export function OrdersPage() {
  return <RequireDataset>{dataset => <Orders dataset={dataset} key={dataset.dataset_id} />}</RequireDataset>;
}
function Orders({ dataset }: { dataset: Dataset }) {
  const { api } = useApi();
  const draft = useQuoteDraft(dataset.dataset_id);
  const quote = useQuery({queryKey:['quote',dataset.dataset_id,draft.quoteId],enabled:Boolean(draft.quoteId),
    queryFn:({signal})=>api.getQuote(draft.quoteId!,dataset.dataset_id,signal)});
  return <div className="page"><header className="page-head"><div><h1>Заказы и склад</h1><p className="lead">Подтверждение, резерв, передача и фактический расход — отдельные действия.</p></div>
    <a className="btn" href={href('orders', 'documents')}><FileText size={16} aria-hidden="true" />Документы заказов</a>
  </header>
    <BasketPanel dataset={dataset} />
    {quote.isLoading && draft.quoteId && <LoadingState label="Загружаем текущий расчёт…" />}
    {quote.error && <ErrorState error={quote.error} onRetry={()=>quote.refetch()} />}
    {quote.data && (!sameInputs(quote.data,buildRequest(draft,dataset.dataset_id,kbVersionOf(dataset)).request)||quote.data.stale) && <StaleNotice>Параметры заявки изменились. <a href={href('workplace')}>Обновите итог заявки</a> перед привязкой к новому заказу. Сохранённые заказы доступны отдельно.</StaleNotice>}
    <OrderFlowPanel dataset={dataset} quote={quote.data && sameInputs(quote.data,buildRequest(draft,dataset.dataset_id,kbVersionOf(dataset)).request) && !quote.data.stale ? quote.data : null} />
  </div>;
}
export function EconomicsPage() {
  return <RequireDataset>{dataset => <div className="page" key={dataset.dataset_id}>
    <header className="page-head"><div><h1>Экономика</h1><p className="lead">Выберите расчёт по настоящим трудозамерам или отдельный сценарий с явно заданными допущениями.</p></div></header>
    <EconomicsPanel dataset={dataset} />
  </div>}</RequireDataset>;
}
