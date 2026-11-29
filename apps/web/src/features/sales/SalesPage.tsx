import { MaterialThumb } from '../../ui/MaterialThumb';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, ExternalLink, RefreshCw, Sparkles, Upload } from 'lucide-react';
import { useMemo, useState } from 'react';
import { newIdempotencyKey } from '../../api/client';
import { useApi } from '../../api/context';
import { asApiError } from '../../api/errors';
import type { Buyer, BuyerRegistry, Dataset, PlanSummary, SaleCard } from '../../api/types';
import { formatDateTime, formatInt, formatMoney } from '../../lib/format';
import { href } from '../../state/router';
import { useAppStore } from '../../state/store';
import { Button, ConfirmDialog, Details, EmptyState, ErrorState, Field, LoadingState, Metric, Panel, StatusBadge, TableWrap, type Tone } from '../../ui/kit';
import { isMutable } from '../shell/dataset';
import { RequireDataset } from '../shell/RequireDataset';
import { PLAN_STATUS_LABEL } from '../cutting/labels';
import { humanText } from '../../ui/human';

export function SalesPage() {
  return <RequireDataset>{dataset => <Sales dataset={dataset} key={dataset.dataset_id} />}</RequireDataset>;
}

const CARD_STATUS: Record<NonNullable<SaleCard['status']>, { label: string; tone: Tone }> = {
  draft: { label: 'Черновик — требует проверки', tone: 'neutral' },
  ready: { label: 'Проверена, готова к экспорту', tone: 'ok' },
  stale: { label: 'Устарела — экспорт заблокирован', tone: 'stale' },
};

const FACTOR_RE = /^0\.(?:[3-6]\d?|70?)$/;

/** Allowed card coefficient: 0.30–0.70 inclusive, decimal string (validated again by the server). */
export function factorError(value: string): string | null {
  const text = value.replace(',', '.').trim();
  if (!FACTOR_RE.test(text)) return 'Коэффициент от 0,30 до 0,70 (например 0,50)';
  return null;
}

function useRegistry(datasetId: string) {
  const { api } = useApi();
  const [selectedVersion, selectVersion] = useState('');
  const registries = useQuery({ queryKey: ['buyer-registries', datasetId], queryFn: ({ signal }) => api.listBuyerRegistries(datasetId, signal) });
  // The API does not guarantee list order; a content hash cannot identify the newest import.
  const ordered = [...(registries.data ?? [])].sort((a, b) => String(a.created_at ?? '').localeCompare(String(b.created_at ?? '')));
  const version = ordered.some(row => row.version === selectedVersion) ? selectedVersion : ordered.at(-1)?.version ?? null;
  const buyers = useQuery({
    queryKey: ['buyers', datasetId, version],
    enabled: Boolean(version),
    queryFn: ({ signal }) => api.listBuyers(datasetId, version as string, signal),
  });
  return { registries, version, buyers, selectVersion };
}

function Sales({ dataset }: { dataset: Dataset }) {
  const { api } = useApi();
  const queryClient = useQueryClient();
  const activePlanId = useAppStore(state => state.activePlanIds[dataset.dataset_id]);
  const plans = useQuery({ queryKey: ['plans', dataset.dataset_id], queryFn: ({ signal }) => api.listPlans(dataset.dataset_id, signal) });
  const { registries, version, buyers, selectVersion } = useRegistry(dataset.dataset_id);
  const registryNeedsReview = registries.data?.find(registry => registry.version === version)?.status === 'needs_review';
  const cards = useQuery({ queryKey: ['sale-cards', dataset.dataset_id], queryFn: ({ signal }) => api.listSaleCards(dataset.dataset_id, signal) });
  const [planId, setPlanId] = useState<string>('');
  const [factor, setFactor] = useState('0.50');
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState(newIdempotencyKey);
  const [exportSelection, setExportSelection] = useState<{key: string; ids: string[]} | null>(null);
  const chosenPlan: PlanSummary | undefined =
    plans.data?.find(plan => plan.plan_id === (planId || activePlanId)) ?? plans.data?.find(plan => plan.status === 'committed') ?? plans.data?.[0];
  const selectionKey = `${dataset.dataset_id}:${chosenPlan?.plan_id ?? ''}:${chosenPlan?.revision ?? ''}:${version ?? ''}`;
  // Live re-check of fully free ORIGINAL pieces right now (C2 /plans/{id}/free-remnants), not the stored list.
  const free = useQuery({
    queryKey: ['free-remnants', dataset.dataset_id, chosenPlan?.plan_id, chosenPlan?.revision],
    enabled: Boolean(chosenPlan),
    queryFn: ({ signal }) => api.freeRemnants(chosenPlan!.plan_id, dataset.dataset_id, signal),
  });
  const freeCount = free.data?.count ?? 0;

  const generate = useMutation({
    mutationFn: (plan: PlanSummary) =>
      api.createSaleCards(
        { dataset_id: dataset.dataset_id, plan_id: plan.plan_id, plan_revision: plan.revision, buyer_registry_version: version as string, factor: factor.replace(',', '.') },
        key,
      ),
    onSuccess: created => {
      setOpen(false);
      setKey(newIdempotencyKey());
      setExportSelection({key: selectionKey, ids: created.flatMap(card => card.card_id ? [card.card_id] : [])});
      queryClient.invalidateQueries({ queryKey: ['sale-cards', dataset.dataset_id] });
    },
  });

  const list = cards.data ?? [];
  const staleCount = list.filter(card => card.status === 'stale').length;
  const selectedCards = list.filter(card => card.plan_id === chosenPlan?.plan_id && card.plan_revision === chosenPlan?.revision && card.buyer_registry_version === version);
  const readyCount = new Set(selectedCards.filter(card => card.status === 'ready').map(card => card.remnant_id)).size;
  const readyCards = selectedCards.filter(card => card.status === 'ready' && card.card_id && Number.isInteger(card.version));
  const exportIds = exportSelection?.key === selectionKey ? exportSelection.ids : readyCards.length === 5 ? readyCards.map(card => card.card_id as string) : [];
  const exportCards = readyCards.filter(card => exportIds.includes(card.card_id as string));
  const exportReady = isMutable(dataset) && Boolean(version) && chosenPlan?.status === 'committed' && !registryNeedsReview && !cards.isFetching && !cards.isError &&
    exportCards.length === 5 && new Set(exportCards.map(card => card.remnant_id)).size === 5;
  const download = useMutation({mutationFn: () => api.exportSaleCards({dataset_id: dataset.dataset_id,
    cards: exportCards.map(card => ({card_id: card.card_id as string, expected_version: card.version as number}))}),
    onSuccess: blob => {
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a'); link.href = url; link.download = 'GlassFlow-working-sale-cards.csv';
      document.body.appendChild(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1_000);
    },
    onError: () => { void cards.refetch(); void free.refetch(); void plans.refetch(); },
  });
  const buyerByName = useMemo(() => new Map((buyers.data ?? []).map(buyer => [buyer.name, buyer])), [buyers.data]);
  const factorProblem = factorError(factor);

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <p className="eyebrow">Продажа остатков</p>
          <h1>Пять карточек свободных исходных кусков</h1>
          <p className="lead">
            Карточки связаны с выбранной ревизией плана. Цена = полная площадь × ставка справочника материалов × коэффициент 0,30–0,70 — только для карточки,
            не скидка каталога. Публикация вовне не выполняется.
          </p>
        </div>
      </header>
      <Panel
        title="План-основание и реестр"
        actions={
          <a className="link-btn" href={href('cutting')}>
            Открыть раскрой
          </a>
        }
      >
        {plans.isLoading && <LoadingState />}
        {plans.isError && <ErrorState error={plans.error} onRetry={() => plans.refetch()} context="Планы раскроя" />}
        {plans.data && plans.data.length === 0 && <EmptyState title="Планов раскроя нет">Сначала постройте и подтвердите план в разделе «Остатки и раскрой».</EmptyState>}
        {registries.isError && <ErrorState error={registries.error} onRetry={() => registries.refetch()} context="Реестры покупателей" />}
        {registries.data && registries.data.length === 0 && (
          <EmptyState title="Реестр покупателей не импортирован">Ниже загрузите список организаций и файл с проверенными источниками — без них карточки не создаются.</EmptyState>
        )}
        {plans.data && plans.data.length > 0 && chosenPlan && (
          <div className="row wrap align-end">
            <label className="inline-field">
              План
              <select value={chosenPlan.plan_id} onChange={event => setPlanId(event.target.value)}>
                {plans.data.map(plan => (
                  <option key={plan.plan_id} value={plan.plan_id}>
                    План · ревизия {plan.revision} · {PLAN_STATUS_LABEL[plan.status] ?? 'Требует проверки'} · {Math.round((plan.coverage ?? 0) * 100)}%
                  </option>
                ))}
              </select>
            </label>
            <Metric
              label="Свободных исходных кусков (сейчас)"
              value={free.isLoading ? '…' : free.isError ? 'ошибка' : freeCount}
              tone={free.data?.minimum_free_remnants_met ? 'ok' : 'warn'}
              detail={free.data?.no_longer_free_remnant_ids.length ? `заняты после плана: ${free.data.no_longer_free_remnant_ids.join(', ')}` : 'живая перепроверка склада'}
            />
            <Metric label="Реестр покупателей" value={registryNeedsReview ? 'Требует проверки' : version ? 'Подключён' : 'Не выбран'} tone={registryNeedsReview ? 'warn' : 'neutral'} />
            <Field label="Коэффициент" error={factorProblem ?? undefined} hint="0,50 — проектное значение, не оценка рынка">
              {props => <input {...props} value={factor} onChange={event => setFactor(event.target.value)} style={{ width: 110 }} />}
            </Field>
            <Button
              variant="primary"
              icon={<Sparkles size={14} aria-hidden="true" />}
              onClick={() => setOpen(true)}
              disabled={freeCount < 5 || !version || registryNeedsReview || Boolean(factorProblem)}
            >
              Сгенерировать 5 карточек
            </Button>
            {free.isError && <ErrorState error={free.error} onRetry={() => free.refetch()} context="Перепроверка свободных кусков" />}
            {free.data && freeCount < 5 && (
              <p className="small text-warn">Меньше пяти свободных кусков. Пересчитайте раскрой с условием пяти свободных; фиктивные куски не создаются.</p>
            )}
          </div>
        )}
      </Panel>

      <Panel
        title="Карточки"
        subtitle={staleCount ? `Устаревшие карточки: ${staleCount}. После изменения плана или резерва перепроверьте подбор или создайте карточки заново.` : undefined}
        actions={
          <div className="row wrap"><StatusBadge tone={exportReady ? 'ok' : list.length ? 'warn' : 'neutral'}>
            {exportReady ? 'Экспорт разрешен' : list.length ? `Экспорт заблокирован: готовы ${readyCount} из 5` : 'Нет карточек'}
          </StatusBadge><Button icon={<Download size={14} aria-hidden="true" />} disabled={!exportReady} busy={download.isPending} onClick={() => download.mutate()}>Скачать рабочие карточки CSV</Button></div>
        }
      >
        {cards.isLoading && <LoadingState />}
        {cards.isError && <ErrorState error={cards.error} onRetry={() => cards.refetch()} context="Карточки" />}
        {download.error && <ErrorState error={download.error} context="Экспорт рабочих карточек" />}
        {chosenPlan && chosenPlan.status !== 'committed' && <p>Для скачивания подтвердите выбранную ревизию в разделе раскроя.</p>}
        {readyCards.length > 0 && <p className="small">Выберите пять карточек разных свободных кусков. Сервер перепроверит их перед скачиванием. Это рабочий CSV; принятый конкурсный комплект скачивается в разделе прогонов.</p>}
        {cards.data && list.length === 0 && <EmptyState title="Карточек пока нет">Сгенерируйте их для выбранного плана.</EmptyState>}
        <div className="cards-grid">
          {list.map(card => (
            <div key={card.card_id ?? card.remnant_id}>
              {readyCards.includes(card) && <label className="check"><input type="checkbox" aria-label={`Включить в CSV: ${card.remnant_id}`} checked={exportIds.includes(card.card_id as string)} onChange={event => {
                setExportSelection({key: selectionKey, ids: event.target.checked ? [...exportIds, card.card_id as string] : exportIds.filter(id => id !== card.card_id)});
              }} />Включить в рабочий CSV</label>}
              <SaleCardView dataset={dataset} card={card} buyerByName={buyerByName} />
            </div>
          ))}
        </div>
      </Panel>

      <BuyersRegistry dataset={dataset} buyers={buyers.data} state={buyers} version={version} registries={registries.data ?? []} onSelectVersion={selectVersion} />

      {chosenPlan && version && (
        <ConfirmDialog
          open={open}
          onOpenChange={value => {
            setOpen(value);
            if (!value) generate.reset();
          }}
          title="Сгенерировать карточки"
          action="Сервер выберет пять разных полностью неиспользованных исходных кусков выбранной ревизии плана и подберет по три покупателя из реестра по профилю применения."
          affected={[
            { label: 'План', value: <span>Ревизия {chosenPlan.revision}<Details summary="Номер плана для поддержки">{chosenPlan.plan_id}</Details></span> },
            { label: 'Свободных кусков сейчас', value: String(freeCount) },
            { label: 'Коэффициент', value: factor.replace('.', ',') },
            { label: 'Реестр покупателей', value: <span>Выбранный реестр<Details summary="Версия для поддержки">{version}</Details></span> },
          ]}
          confirmLabel="Сгенерировать"
          onConfirm={() => generate.mutate(chosenPlan)}
          busy={generate.isPending}
          error={generate.error}
        />
      )}
    </div>
  );
}

function SaleCardView({ dataset, card, buyerByName }: { dataset: Dataset; card: SaleCard; buyerByName: Map<string, Buyer> }) {
  const { api } = useApi();
  const queryClient = useQueryClient();
  const [factor, setFactor] = useState(card.factor ?? '0.50');
  const [key, setKey] = useState(newIdempotencyKey);
  const recheck = useMutation({
    mutationFn: () => api.recheckSaleCard(card.card_id as string, dataset.dataset_id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['sale-cards', dataset.dataset_id] }),
  });
  const update = useMutation({
    mutationFn: () => api.updateSaleCard(card.card_id as string, { dataset_id: dataset.dataset_id, expected_version: card.version ?? 0, factor: factor.replace(',', '.') }, key),
    onSuccess: () => {
      setKey(newIdempotencyKey());
      queryClient.invalidateQueries({ queryKey: ['sale-cards', dataset.dataset_id] });
    },
    onError: error => {
      if (asApiError(error).kind === 'conflict') {
        setKey(newIdempotencyKey());
        queryClient.invalidateQueries({ queryKey: ['sale-cards', dataset.dataset_id] });
      }
    },
  });
  const status = card.status ? CARD_STATUS[card.status] : null;
  const problem = factorError(factor);
  return (
    <article className={`sale-card${card.status === 'stale' ? ' is-stale' : ''}`} aria-label={`Карточка ${card.remnant_id}`}>
      <header>
        <span className="mono">{card.remnant_id}</span>
        {status && <StatusBadge tone={status.tone}>{status.label}</StatusBadge>}
      </header>
      <div className="sale-material"><MaterialThumb material={card.title} large /><h3>{card.title}</h3></div>
      <p className="small">{card.description}</p>
      <dl className="kv compact">
        <div className="kv-row">
          <dt>Цена карточки</dt>
          <dd>
            <strong>{formatMoney(card.price_tg, { fixed2: true })}</strong>
          </dd>
        </div>
        <div className="kv-row">
          <dt>Коэффициент</dt>
          <dd>{(card.factor ?? '—').replace('.', ',')} от оценки материала</dd>
        </div>
        {card.plan_id && (
          <div className="kv-row">
            <dt>План</dt>
            <dd className="mono">
              Ревизия {card.plan_revision}<Details summary="Номер плана для поддержки">{card.plan_id}</Details>
            </dd>
          </div>
        )}
        {card.remnant_version !== undefined && card.remnant_version !== null && (
          <div className="kv-row">
            <dt>Версия куска</dt>
            <dd>{card.remnant_version}</dd>
          </div>
        )}
      </dl>
      {card.assumptions && <p className="small muted">{card.assumptions}</p>}
      <div>
        <strong className="small">Целевой покупатель: {card.target_buyer}</strong>
        <ol className="buyers small">
          {card.top3_buyers.map(name => {
            const buyer = buyerByName.get(name);
            return (
              <li key={name}>
                {name}
                {buyer ? (
                  <>
                    {' '}
                    · {buyer.category}, {buyer.city}
                    <Details summary="Почему этот покупатель">
                      <p>{buyer.why}</p>
                      {card.buyer_matches?.filter(match => match.name === name).map(match => <div key={match.buyer_id}>
                        <p>{match.explanation}</p><p>{match.activity}</p>
                        <p>{match.dimensions_basis}</p>
                        <p>Размер куска {match.dimensions.length_mm}×{match.dimensions.width_mm} мм · версия куска {match.remnant_version} · проверено {match.checked_at}</p>
                        <Details summary="Код материала для поддержки">{match.material_id}</Details>
                        <p>Интерес покупателя не подтвержден. {match.constraints?.join('; ')}</p>
                      </div>)}
                      <a href={buyer.source_url} target="_blank" rel="noreferrer noopener">
                        Источник <ExternalLink size={11} aria-hidden="true" />
                      </a>
                    </Details>
                  </>
                ) : (
                  <span className="text-warn"> · нет в загруженном реестре</span>
                )}
              </li>
            );
          })}
        </ol>
      </div>
      {card.stale_reason && <><p className="small text-warn">{humanText(card.stale_reason, 'Данные карточки изменились. Проверьте свободный кусок и создайте актуальную карточку.')}</p><Details summary="Причина изменения для поддержки">{card.stale_reason}</Details></>}
      {card.card_id && card.status !== 'stale' && isMutable(dataset) && (
        <form
          className="row align-end"
          onSubmit={event => {
            event.preventDefault();
            if (!problem) update.mutate();
          }}
        >
          <Field label="Новый коэффициент" error={problem ?? undefined}>
            {props => <input {...props} value={factor} onChange={event => setFactor(event.target.value)} style={{ width: 100 }} />}
          </Field>
          <Button type="submit" busy={update.isPending} disabled={Boolean(problem) || factor.replace(',', '.') === card.factor}>
            Пересчитать цену
          </Button>
        </form>
      )}
      {update.error && <ErrorState error={update.error} />}
      {card.card_id && (
        <Button variant="ghost" icon={<RefreshCw size={14} aria-hidden="true" />} onClick={() => recheck.mutate()} busy={recheck.isPending}>
          Перепроверить по текущему плану и складу
        </Button>
      )}
      {recheck.error && <ErrorState error={recheck.error} />}
    </article>
  );
}

function BuyersRegistry({
  dataset,
  buyers,
  state,
  version,
  registries,
  onSelectVersion,
}: {
  dataset: Dataset;
  buyers: Buyer[] | undefined;
  state: { isLoading: boolean; isError: boolean; error: unknown; refetch: () => unknown };
  version: string | null;
  registries: BuyerRegistry[];
  onSelectVersion: (version: string) => void;
}) {
  const { api } = useApi();
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState('');
  const [csv, setCsv] = useState<File | null>(null);
  const [evidence, setEvidence] = useState<File | null>(null);
  const [key, setKey] = useState(newIdempotencyKey);
  const importMutation = useMutation({
    mutationFn: () => api.importBuyers(dataset.dataset_id, csv!, evidence!, key),
    onSuccess: result => {
      setKey(newIdempotencyKey());
      if (typeof result.version === 'string') onSelectVersion(result.version);
      queryClient.invalidateQueries({ queryKey: ['buyer-registries', dataset.dataset_id] });
    },
  });
  const stats = useMemo(() => {
    const list = buyers ?? [];
    return {
      total: list.length,
      unique: new Set(list.map(buyer => buyer.name.trim().toLowerCase())).size,
      astana: list.filter(buyer => /астана/i.test(buyer.city)).length,
      categories: new Set(list.map(buyer => buyer.category)).size,
    };
  }, [buyers]);
  const shown = (buyers ?? []).filter(buyer => !filter || `${buyer.name} ${buyer.category} ${buyer.city}`.toLowerCase().includes(filter.toLowerCase()));
  return (
    <Panel title="Реестр покупателей" subtitle="Публичные организации. Оценка соответствия профиля — экспертный ориентир, не вероятность покупки. Сообщения не отправляются.">
      {registries.length > 0 && <label>Версия реестра покупателей<select aria-label="Версия реестра покупателей" value={version ?? ''} onChange={event => onSelectVersion(event.target.value)}>{registries.map((registry, index) => <option key={registry.version} value={registry.version}>Реестр {index + 1} · {typeof registry.created_at === 'string' ? formatDateTime(registry.created_at) : 'дата не записана'}{registry.status === 'needs_review' ? ' · требует проверки' : ''}</option>)}</select></label>}
      <Details summary="Загрузить реестр и подтверждающие источники">
        <form
          className="row wrap align-end"
          onSubmit={event => {
            event.preventDefault();
            if (csv && evidence) importMutation.mutate();
          }}
        >
          <Field label="CSV реестра">{props => <input {...props} type="file" accept=".csv" onChange={event => setCsv(event.target.files?.[0] ?? null)} />}</Field>
          <Field label="Основания и источники (JSON)">{props => <input {...props} type="file" accept=".json" onChange={event => setEvidence(event.target.files?.[0] ?? null)} />}</Field>
          <Button type="submit" icon={<Upload size={14} aria-hidden="true" />} disabled={!csv || !evidence} busy={importMutation.isPending}>
            Проверить и импортировать
          </Button>
        </form>
        {importMutation.isSuccess && <StatusBadge tone={importMutation.data?.status === 'needs_review' ? 'warn' : 'ok'}>{importMutation.data?.status === 'needs_review' ? 'Реестр загружен, но требует исправления' : 'Реестр импортирован'}</StatusBadge>}
        {Array.isArray(importMutation.data?.errors) && importMutation.data.errors.length > 0 && <ul role="alert">{importMutation.data.errors.map((error, index) => <li key={index}>{humanText(typeof error === 'string' ? error : null)}</li>)}</ul>}
        {importMutation.error && <ErrorState error={importMutation.error} context="Импорт реестра" />}
      </Details>
      {!version && <p className="small muted">Реестр для этого набора еще не загружен.</p>}
      {state.isLoading && version && <LoadingState />}
      {state.isError && <ErrorState error={state.error} onRetry={() => state.refetch()} context="Реестр" />}
      {buyers && (
        <>
          <div className="metrics-row">
            <Metric label="Организаций" value={stats.total} tone={stats.total === 50 && stats.unique === 50 ? 'ok' : 'warn'} detail={`уникальных: ${stats.unique}`} />
            <Metric label="В Астане" value={stats.astana} tone={stats.astana >= 30 ? 'ok' : 'warn'} detail="требуется ≥ 30" />
            <Metric label="Категорий" value={stats.categories} tone={stats.categories >= 5 ? 'ok' : 'warn'} detail="требуется ≥ 5" />
          </div>
          <label className="inline-field">
            Поиск
            <input type="search" value={filter} onChange={event => setFilter(event.target.value)} />
          </label>
          <TableWrap label="Покупатели" maxHeight={420}>
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Организация</th>
                  <th scope="col">Город</th>
                  <th scope="col">Категория</th>
                  <th scope="col">Возможное применение</th>
                  <th scope="col" className="num">
                    Соответствие профиля
                  </th>
                  <th scope="col">Источник</th>
                </tr>
              </thead>
              <tbody>
                {shown.map(buyer => (
                  <tr key={buyer.buyer_id ?? buyer.name}>
                    <td>
                      <a href={buyer.url} target="_blank" rel="noreferrer noopener">
                        {buyer.name}
                      </a>
                    </td>
                    <td>{buyer.city}</td>
                    <td>{buyer.category}</td>
                    <td className="small">{buyer.why}</td>
                    <td className="num">{formatInt(buyer.score)}</td>
                    <td>
                      <a href={buyer.source_url} target="_blank" rel="noreferrer noopener" aria-label={`Источник: ${buyer.name}`}>
                        <ExternalLink size={13} aria-hidden="true" />
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        </>
      )}
    </Panel>
  );
}
