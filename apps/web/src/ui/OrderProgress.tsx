const STAGES=['Черновик','Подтверждено','В резерве','Склад проверен','Передано в работу','Расход подтверждён'];
const INDEX:Record<string,number>={draft:0,needs_review:0,ready:0,stale:0,confirmed:1,reserved:2,checked:3,handed_over:4,completed:5,cancelled:-1};
export function OrderProgress({state}:{state:string}) {
 const current=INDEX[state]??-1;
 return <ol className="order-progress" aria-label="Путь заказа">{STAGES.map((label,i)=><li key={label} className={i<current?'done':i===current?'current':''} aria-current={i===current?'step':undefined}>{label}</li>)}</ol>;
}
