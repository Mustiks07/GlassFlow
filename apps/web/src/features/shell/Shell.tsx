import { useQuery } from '@tanstack/react-query';
import {
  Boxes,
  Copy,
  FlaskConical,
  Gauge,
  LayoutDashboard,
  PlayCircle,
  Settings,
  Store,
  Users,
  ClipboardList, Calculator, Search, ListTodo,
} from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';
import { useApi } from '../../api/context';
import { newIdempotencyKey } from '../../api/client';
import type { Dataset } from '../../api/types';
import { useQueryClient, useMutation } from '@tanstack/react-query';
import { SECTIONS, href, navigate, type Section, useRoute } from '../../state/router';
import { useAppStore } from '../../state/store';
import { Button, ConfirmDialog, Details, StatusBadge, SideDialog } from '../../ui/kit';
import { WorkflowPanel } from '../workplace/WorkflowPanel';
import { MODE_LABEL, MODE_SHORT, useCurrentDataset } from './dataset';

const ICONS: Record<Section, typeof Boxes> = {
  workplace: LayoutDashboard,
  orders: ClipboardList,
  economics: Calculator,
  cutting: Boxes,
  sales: Store,
  clients: Users,
  managers: Gauge,
  runs: PlayCircle,
  settings: Settings,
};

export function Shell({ children }: { children: ReactNode }) {
  const route = useRoute();
  const { transportKind } = useApi();
  const active = SECTIONS.find(item => item.id === route.section) ?? SECTIONS[0];
  const { dataset, datasets } = useCurrentDataset();
  const [queueOpen,setQueueOpen]=useState(false);
  const [searchOpen,setSearchOpen]=useState(false);
  const [search,setSearch]=useState('');
  useEffect(()=>{const key=(e:KeyboardEvent)=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();setSearchOpen(v=>!v);}};window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key);},[]);
  useEffect(()=>setQueueOpen(false),[route]);
  return (
    <div className={`app${!dataset && route.section==='workplace' && datasets.data?.length===0?' onboarding-shell':''}`}>
      <a className="skip-link" href="#main-content">
        К содержимому
      </a>
      <aside className="sidebar">
        <a className="brand" href={href('workplace')} aria-label="GlassFlow, рабочее место">
          <img src="/brand/glassflow-g-master.svg" width="32" height="32" alt="" />
          <span>
            GlassFlow<small>Рабочее место KSM</small>
          </span>
        </a>
        <nav aria-label="Основная навигация">
          {[{label:'Работа',ids:['workplace','orders','clients']},{label:'Склад',ids:['cutting','sales']},{label:'Анализ',ids:['managers','economics']},{label:'Система',ids:['runs','settings']}].map(group=><div className="nav-group" key={group.label}><p className="nav-group-label">{group.label}</p><ul>
            {SECTIONS.filter(s=>group.ids.includes(s.id)).map(section => {
              const Icon = ICONS[section.id];
              const current = section.id === route.section;
              return (
                <li key={section.id}>
                  <a className={current ? 'nav-item active' : 'nav-item'} href={href(section.id)} aria-current={current ? 'page' : undefined}>
                    <Icon size={17} aria-hidden="true" />
                    <span>
                      {section.label}
                    </span>
                  </a>
                </li>
              );
            })}
          </ul></div>)}
        </nav>
        <div className="dataset-card"><span className="small muted">Набор данных</span><DatasetSwitcher /></div>
        <ReadinessFooter />
      </aside>
      <div className="main-shell">
        {transportKind === 'fixture' && (
          <div className="fixture-banner" role="note">
            <FlaskConical size={15} aria-hidden="true" /> ТЕСТОВЫЙ РЕЖИМ FIXTURE: данные из изолированного тестового адаптера, не
            результат backend. Для приемки используйте обычную сборку.
          </div>
        )}
        <header className="topbar">
          <div className="crumbs">
            <span className="crumb-app">GlassFlow</span>
            <span aria-hidden="true">/</span>
            <span className="crumb-page">{active.label}</span>
          </div>
          <div className="row topbar-actions"><Button variant="ghost" onClick={()=>setSearchOpen(true)} icon={<Search size={14} />}>Найти раздел <kbd>Ctrl K</kbd></Button>{dataset && <ModeBadge dataset={dataset} />}<Button onClick={()=>setQueueOpen(true)} icon={<ListTodo size={15} />}>Очередь</Button></div>
        </header>
        <main id="main-content" tabIndex={-1}>
          {children}
        </main>
      </div>
      <SideDialog open={queueOpen} onOpenChange={setQueueOpen} title="Очередь действий">{dataset?<WorkflowPanel dataset={dataset} expanded />:<p>Сначала выберите набор данных.</p>}</SideDialog>
      <SideDialog open={searchOpen} onOpenChange={setSearchOpen} title="Найти раздел"><label className="field">Название раздела<input autoFocus type="search" value={search} onChange={e=>setSearch(e.target.value)} /></label><nav className="command-results" aria-label="Результаты поиска разделов">{SECTIONS.filter(s=>(s.label+' '+s.short).toLowerCase().includes(search.toLowerCase())).map(s=><a key={s.id} href={href(s.id)} onClick={()=>setSearchOpen(false)}>{s.label}<small>{s.short}</small></a>)}{!SECTIONS.some(s=>(s.label+' '+s.short).toLowerCase().includes(search.toLowerCase()))&&<p>Раздел не найден. Попробуйте «склад» или «экономика».</p>}</nav></SideDialog>
    </div>
  );
}

function ReadinessFooter() {
  const { api } = useApi();
  const ready = useQuery({ queryKey: ['ready'], queryFn: ({ signal }) => api.ready(signal), refetchInterval: 30_000, retry: 0 });
  let tone: 'ok' | 'warn' | 'error' | 'pending' = 'pending';
  let text = 'Проверяем приложение…';
  if (ready.isError) {
    tone = 'error';
    text = 'Нет связи с приложением';
  } else if (ready.data) {
    tone = ready.data.status === 'ready' ? 'ok' : 'warn';
    text = ready.data.status === 'ready' ? 'Готово' : ready.data.status === 'degraded' ? 'Частично готово' : 'Каркас: модули не готовы';
  }
  return (
    <div className="sidebar-foot" aria-live="polite">
      <StatusBadge tone={tone}>{text}</StatusBadge>
      {ready.data && (
        <small>
          Данные: {ready.data.database ? 'доступны' : 'не готовы'}
          {ready.data.worker !== undefined && ` · расчёты: ${ready.data.worker ? 'доступны' : 'недоступны'}`}
          {ready.data.ai !== undefined && ` · ИИ: ${ready.data.ai === 'available' ? 'доступен' : ready.data.ai === 'unchecked' ? 'не проверен' : 'ограничен'}`}
        </small>
      )}
      {ready.isError && (
        <button className="link-btn" onClick={() => ready.refetch()}>
          Проверить снова
        </button>
      )}
    </div>
  );
}

function DatasetSwitcher() {
  const { dataset, datasets, datasetId, missing } = useCurrentDataset();
  const setDataset = useAppStore(state => state.setDataset);
  return (
    <div className="dataset-switcher">
      <label htmlFor="dataset-select" className="visually-hidden">
        Набор данных
      </label>
      <select
        id="dataset-select"
        value={datasetId ?? ''}
        onChange={event => setDataset(event.target.value || null)}
        disabled={datasets.isLoading || datasets.isError}
      >
        <option value="">{datasets.isLoading ? 'Загрузка наборов…' : datasets.isError ? 'Наборы недоступны' : 'Выберите набор данных'}</option>
        {datasets.data?.map(item => (
          <option key={item.dataset_id} value={item.dataset_id}>
            {item.name} · {MODE_SHORT[item.mode]}
          </option>
        ))}
      </select>
      {dataset ? <small className="muted">{MODE_SHORT[dataset.mode]}</small> : <StatusBadge tone={missing ? 'error' : 'neutral'}>{missing ? 'Набор удален' : 'Набор не выбран'}</StatusBadge>}
      {dataset && dataset.mode !== 'workspace' && <WorkingCopyButton dataset={dataset} />}
    </div>
  );
}

export function ModeBadge({ dataset }: { dataset: Dataset }) {
  return (
    <span className={`mode-badge mode-${dataset.mode}`}>
      {MODE_LABEL[dataset.mode]}
    </span>
  );
}

export function WorkingCopyButton({ dataset, label = 'Рабочая копия' }: { dataset: Dataset; label?: string }) {
  const { api } = useApi();
  const queryClient = useQueryClient();
  const setDataset = useAppStore(state => state.setDataset);
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState(newIdempotencyKey);
  const mutation = useMutation({
    mutationFn: () => api.createWorkingCopy(dataset.dataset_id, `Рабочая копия · ${dataset.name}`, key),
    onSuccess: created => {
      queryClient.invalidateQueries({ queryKey: ['datasets'] });
      setDataset(created.dataset_id);
      setOpen(false);
      setKey(newIdempotencyKey());
      navigate('workplace');
    },
  });
  return (
    <>
      <Button icon={<Copy size={14} aria-hidden="true" />} onClick={() => setOpen(true)}>
        {label}
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={value => {
          setOpen(value);
          if (!value) mutation.reset();
        }}
        title="Создать рабочую копию"
        action="Будет создан новый изменяемый набор. Исходный снимок останется неизменным; резервы, замеры и цены рабочей копии не попадут в конкурсный прогон."
        affected={[
          { label: 'Источник', value: dataset.name },
          { label: 'Режим источника', value: MODE_LABEL[dataset.mode] },
          { label: 'Сведения для поддержки', value: <Details summary="Номер исходного набора"><span className="mono">{dataset.dataset_id}</span></Details> },
        ]}
        confirmLabel="Создать рабочую копию"
        onConfirm={() => mutation.mutate()}
        busy={mutation.isPending}
        error={mutation.error}
      />
    </>
  );
}
