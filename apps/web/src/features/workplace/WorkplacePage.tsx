import { useState } from 'react';
import type { Dataset, Quote } from '../../api/types';
import { RequireDataset } from '../shell/RequireDataset';
import { AssistantPanel } from './AssistantPanel';
import { CandidatePanel } from './CandidatePanel';
import { CrmBlock } from './CrmBlock';
import { QuotePanel } from './QuotePanel';
import { IntentPlanPanel } from './IntentPlanPanel';
import { OrderFlowPanel } from './OrderFlowPanel';
import { Button, Details, StatusBadge } from '../../ui/kit';
import { formatMoney, formatDims } from '../../lib/format';
import { useAppStore, useQuoteDraft } from '../../state/store';
import { href } from '../../state/router';

export function WorkplacePage() {
  return <RequireDataset>{dataset => <Workplace dataset={dataset} key={dataset.dataset_id} />}</RequireDataset>;
}
function Workplace({ dataset }: { dataset: Dataset }) {
  const [quote, setQuote] = useState<Quote | null>(null);
  const [quoteStale, setQuoteStale] = useState(false);
  const [quoteBusy,setQuoteBusy]=useState(false);
  const draft = useQuoteDraft(dataset.dataset_id);
  const updateDraft = useAppStore(state => state.updateQuoteDraft);
  const confirmed=quote?.status==='confirmed';
  return <div className="page request-page">
    <header className="page-head"><div><h1>Заявка</h1><p className="lead">Разберите запрос, проверьте параметры и подтвердите предложение.</p></div></header>
    {!quote && !draft.request && <div className="panel stack"><strong>Первая заявка: три шага</strong>
      {dataset.mode !== 'workspace' && <p>Для сохранения заказа и резерва нужна рабочая копия. <a href={href('settings', 'data')}>Открыть наборы и создать рабочую копию</a>.</p>}
      <p>1. Введите запрос клиента ниже и нажмите «Отправить ассистенту». 2. Проверьте товар, размеры, количество и обработку в расчёте. 3. Подтвердите предложение; для заказа отдельно выберите кусок и резерв.</p>
      <div><Button onClick={() => updateDraft(dataset.dataset_id, { request: 'Стекло 6 мм прозрачное 45 см × 370 мм, 2 штуки, евро-кромка по всем сторонам' })}>Вставить учебный пример</Button></div>
      <p className="small muted">Ожидаемый учебный итог по исходному прайсу: 3 976 ₸. Кнопка только заполняет запрос; проверку запускаете вы.</p>
    </div>}
    <div className="workplace-grid">
      <div className="stack request-content">
        <AssistantPanel dataset={dataset} onQuote={setQuote} />
        <QuotePanel dataset={dataset} quote={quote} onQuote={setQuote} onStaleChange={setQuoteStale} onBusyChange={setQuoteBusy} />
        {dataset.mode === 'workspace' && <IntentPlanPanel dataset={dataset} />}
        <Details summary="Лист заказа и задание складу"><OrderFlowPanel dataset={dataset} quote={quote} /></Details>
        <CrmBlock dataset={dataset} quote={quote} />
      </div>
      <aside className="summary-rail" aria-label="Итог заявки">
        <div className="summary-total" aria-live="polite">
          <div className="row"><span className="small muted">Итог заявки</span><StatusBadge tone={quoteStale?'stale':quote?.total_tg==null?'warn':confirmed?'ok':'neutral'}>{quoteStale?'Устарело':!quote?'Нет расчёта':quote.total_tg===null?'Нужно уточнение':confirmed?'Подтверждено':'Предварительно'}</StatusBadge></div>
          <strong className={`summary-money${quoteStale?' strike':''}${quote?.total_tg===null?' unknown-money':''}`}>{!quote?'—':quote.total_tg===null?'Неизвестно':formatMoney(quote.total_tg,{fixed2:true})}</strong>
          {quote && <p className="small muted">{quote.product_name}{quote.dimensions && ` · ${formatDims(quote.dimensions)}`} · {quote.quantity ?? 'уточните'} шт · рев. {quote.revision}</p>}
          {quoteStale && <p className="small text-warn">Параметры изменились. Пересчитайте до подтверждения или резерва.</p>}
          {quoteStale && <Button type="submit" form="quote-form" variant="primary" busy={quoteBusy}>Обновить итог</Button>}
        </div>
        <CandidatePanel dataset={dataset} quote={quote} quoteStale={quoteStale} onQuote={setQuote} />
        <p className="small muted">Подтверждение цены не резервирует склад. Передача и расход фиксируются в заказе.</p>
      </aside>
    </div>
  </div>;
}
