import { useState } from 'react';
import { href } from '../../state/router';
import { useAppStore } from '../../state/store';
import { useCurrentDataset, MODE_LABEL } from './dataset';
import { Button } from '../../ui/kit';

export function DatasetStart({missing=false}:{missing?:boolean}) {
 const {datasets}=useCurrentDataset();const setDataset=useAppStore(s=>s.setDataset);
 const [selected,setSelected]=useState('');
 return <div className="dataset-start"><section className="start-content">
   <a className="start-brand" href={href('workplace')}><img src="/brand/glassflow-g-master.svg" width="32" height="32" alt="" />GlassFlow <span>Рабочее место KSM</span></a>
   <h1>{missing?'Выбранный набор больше не существует':'С каким набором данных работаем?'}</h1>
   <p className="lead">Исходный набор не меняется. Заявки, резервы и расход сохраняются в рабочей копии. Конкурсный снимок — только для прогона.</p>
   {datasets.data?.length ? <fieldset className="start-datasets"><legend>Доступные наборы</legend>{datasets.data.map(d=><label key={d.dataset_id} className={`start-dataset${selected===d.dataset_id?' selected':''}`}><input type="radio" name="start-dataset" value={d.dataset_id} checked={selected===d.dataset_id} onChange={()=>setSelected(d.dataset_id)} /><span><strong>{d.name}</strong><small>{MODE_LABEL[d.mode]}</small></span></label>)}</fieldset>:<p className="start-empty">Набор данных не выбран. Импортируйте пакет: сначала приложение проверит файлы и покажет ошибки.</p>}
   <div className="row">{Boolean(datasets.data?.length)&&<Button variant="primary" disabled={!selected} onClick={()=>setDataset(selected)}>Открыть выбранный набор</Button>}<a className={`btn${datasets.data?.length?'':' btn-primary'}`} href={href('settings','data')}>Импорт и наборы данных</a></div>
   <p className="small muted">Все расчёты, резервы и задачи привязаны к выбранному набору. Рабочую копию можно создать после импорта.</p>
 </section><img className="start-hero" src="/design-assets/hero-glassflow-1600.jpg" alt="" /></div>;
}
