import {useQuery} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import {useApi} from '../../api/context';
import {Details,ErrorState,LoadingState} from '../../ui/kit';
import {formatDateTime} from '../../lib/format';
type Event=components['schemas']['OrderHistory']|components['schemas']['BasketHistory'];
const ACTION:Record<string,string>={create:'Заказ создан',lines:'Позиции уточнены',bind:'Расчёт и склад проверены',confirm:'Предложение подтверждено',reserve:'Резерв подтверждён','warehouse-check':'Склад проверен лично',handover:'Передано в работу',release:'Резерв снят',cancel:'Заказ отменён',stale:'Данные требуют перепроверки','material-use':'Фактический расход подтверждён',material_use:'Фактический расход подтверждён'};
export function OrderJournal({datasetId,id,version,kind}:{datasetId:string;id:string;version:number;kind:'order'|'basket'}){
 const {client}=useApi();const query=useQuery({queryKey:['order-journal',datasetId,kind,id,version],queryFn:()=>client.get<Event[]>(`/${kind==='order'?'order-sheets':'baskets'}/${id}/history`,{query:{dataset_id:datasetId}})});
 return <section className="order-journal" aria-label="Журнал заказа"><h3>Журнал заказа</h3>{query.isLoading&&<LoadingState label="Загружаем историю…"/>}{query.error&&<ErrorState error={query.error} onRetry={()=>query.refetch()}/>}{query.data?.length===0&&<p>Записей пока нет.</p>}<ol>{query.data?.slice().reverse().map(event=><li key={event.event_id}><strong>{ACTION[event.action.split('.').at(-1)??'']??'Изменение заказа'}</strong><small>{formatDateTime(event.recorded_at)} · {event.operator==='system'?'Приложение':event.operator==='local-manager'?'Менеджер':event.operator}</small>{event.note&&<p>{event.note}</p>}<Details summary="Подробности события для поддержки">{event.action} · запись {event.event_id}</Details></li>)}</ol></section>;
}
