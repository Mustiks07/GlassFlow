import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, FileUp, Search } from 'lucide-react';
import { useRef, useState } from 'react';
import { newIdempotencyKey } from '../../api/client';
import { useApi } from '../../api/context';
import { asApiError } from '../../api/errors';
import type { DocumentOrderBundle, DocumentOrderDetail, DocumentOrderLine } from '../../api/types';
import { formatInt, formatMoney } from '../../lib/format';
import { href } from '../../state/router';
import { fieldLabel } from '../../ui/human';
import { Button, Details, EmptyState, ErrorState, KeyValue, LoadingState, Metric, Panel, StatusBadge, TableWrap } from '../../ui/kit';
import { RequireDataset } from '../shell/RequireDataset';
import { WorkingCopyButton } from '../shell/Shell';

export function DocumentOrdersPage() {
  return (
    <RequireDataset>
      {dataset => (
        <div className="page" key={dataset.dataset_id}>
          <header className="page-head">
            <div>
              <h1>Документы заказов</h1>
              <p className="lead">Загрузите учебный CSV, найдите заказ и сверьте расчёт по позициям.</p>
            </div>
            <a className="btn btn-ghost" href={href('orders')}>
              <ArrowLeft size={16} aria-hidden="true" />Заказы и склад
            </a>
          </header>
          {dataset.mode === 'workspace' ? <Documents datasetId={dataset.dataset_id} /> : (
            <Panel title="Выберите рабочую копию">
              <EmptyState title="Импорт документов доступен в рабочей копии"
                action={<WorkingCopyButton dataset={dataset} label="Создать рабочую копию" />}>
                Сохраните документы отдельно от исходного или конкурсного снимка.
              </EmptyState>
            </Panel>
          )}
        </div>
      )}
    </RequireDataset>
  );
}

function Documents({ datasetId }: { datasetId: string }) {
  const { api } = useApi();
  const queryClient = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [upload, setUpload] = useState<{ file: File; key: string } | null>(null);
  const [bundleId, setBundleId] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState('');
  const [selectedOrder, setSelectedOrder] = useState<string | null>(null);
  const search = searchInput.trim();
  const bundlesKey = ['document-orders', datasetId, 'bundles'] as const;
  const bundles = useQuery({
    queryKey: bundlesKey,
    queryFn: ({ signal }) => api.listDocumentOrderBundles(datasetId, signal),
  });
  const bundle = bundles.data?.find(item => item.bundle_id === bundleId) ?? bundles.data?.[0];
  const imported = useMutation({
    mutationFn: ({ file, key }: { file: File; key: string }) => api.importDocumentOrders(datasetId, file, key),
    onSuccess: result => {
      queryClient.setQueryData<DocumentOrderBundle[]>(bundlesKey, current => [
        result, ...(current ?? []).filter(item => item.bundle_id !== result.bundle_id),
      ]);
      setBundleId(result.bundle_id);
      setSearchInput('');
      setSelectedOrder(null);
      setUpload(null);
      if (input.current) input.current.value = '';
      void queryClient.invalidateQueries({ queryKey: bundlesKey });
    },
  });
  const orders = useQuery({
    queryKey: ['document-orders', datasetId, bundle?.bundle_id, 'list', search],
    enabled: Boolean(bundle),
    queryFn: ({ signal }) => api.listDocumentOrders(datasetId, bundle!.bundle_id, search, signal),
  });
  const shownOrder = selectedOrder ?? orders.data?.find(item => item.order_no === search)?.order_no;
  const detail = useQuery({
    queryKey: ['document-orders', datasetId, bundle?.bundle_id, 'order', shownOrder],
    enabled: Boolean(bundle && shownOrder),
    queryFn: ({ signal }) => api.getDocumentOrder(datasetId, bundle!.bundle_id, shownOrder!, signal),
  });

  const uploadForm = (
    <form className="stack" onSubmit={event => {
      event.preventDefault();
      if (upload) imported.mutate(upload);
    }}>
      <label>
        Учебный CSV с позициями заказов
        <input ref={input} type="file" accept=".csv,text/csv" disabled={imported.isPending}
          onChange={event => {
            const file = event.currentTarget.files?.[0];
            setUpload(file ? { file, key: newIdempotencyKey() } : null);
            imported.reset();
          }} />
      </label>
      <div className="row wrap">
        <Button variant="primary" type="submit" busy={imported.isPending} disabled={!upload}
          icon={<FileUp size={15} aria-hidden="true" />}>Загрузить документ</Button>
      </div>
      {imported.error && <ImportError error={imported.error} />}
    </form>
  );

  return (
    <>
      <Panel title="Учебные ведомости" subtitle="Для стекла сначала округляется площадь одной детали до 0,01 м², затем учитывается весь тираж. Для текущей цены откройте «Заявку».">
        {bundles.isLoading && <LoadingState label="Загружаем документы…" />}
        {bundles.isError && <ErrorState error={bundles.error} onRetry={() => bundles.refetch()} context="Документы заказов" />}
        {bundle && (
          <div className="form-row">
            <label>
              Ведомость
              <select value={bundle.bundle_id} onChange={event => {
                setBundleId(event.currentTarget.value);
                setSearchInput('');
                setSelectedOrder(null);
              }}>
                {bundles.data?.map((item, index) => (
                  <option key={item.bundle_id} value={item.bundle_id}>{index + 1}. {item.source_filename}</option>
                ))}
              </select>
            </label>
            <div className="field">
              <span className="small muted">Импортировано</span>
              <span role="status">Заказы: {formatInt(bundle.order_count)} · позиции: {formatInt(bundle.line_count)}</span>
            </div>
          </div>
        )}
        {bundle?.warnings.length ? <ul className="field-error-list">{bundle.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul> : null}
        {bundle ? <Details summary="Загрузить другой CSV">{uploadForm}</Details> : uploadForm}
      </Panel>

      {bundle && (
        <Panel title="Найти заказ">
          <label>
            Номер заказа, заказчик или менеджер
            <input type="search" value={searchInput} onChange={event => {
              setSearchInput(event.currentTarget.value);
              setSelectedOrder(null);
            }} />
          </label>
          {orders.isLoading && <LoadingState label="Ищем заказы…" />}
          {orders.isError && <ErrorState error={orders.error} onRetry={() => orders.refetch()} context="Поиск заказов" />}
          {orders.data?.length === 0 && <EmptyState title="Заказов не найдено">Проверьте номер или измените поиск.</EmptyState>}
          {!!orders.data?.length && (
            <TableWrap label="Заказы из выбранной ведомости" maxHeight={250}>
              <table className="table compact">
                <thead>
                  <tr>
                    <th scope="col">Заказ</th><th scope="col">Дата</th><th scope="col">Заказчик</th>
                    <th scope="col" className="num">Сумма по расчёту</th><th scope="col">Проверка</th>
                  </tr>
                </thead>
                <tbody>
                  {orders.data.map(order => (
                    <tr key={order.order_no} aria-current={shownOrder === order.order_no ? 'true' : undefined}>
                      <th scope="row">
                        <Button variant="ghost" onClick={() => setSelectedOrder(order.order_no)}
                          aria-pressed={shownOrder === order.order_no} icon={<Search size={14} aria-hidden="true" />}>
                          № {order.order_no}
                        </Button>
                      </th>
                      <td>{order.date.replace(/^(\d{4})-(\d{2})-(\d{2})$/, '$3.$2.$1')}</td>
                      <td>{order.customer}</td>
                      <td className="num">{formatMoney(order.computed_total_tg)}</td>
                      <td><ReviewStatus required={order.review_required} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Panel>
      )}
      {detail.isLoading && <LoadingState label="Загружаем позиции заказа…" />}
      {detail.isError && <ErrorState error={detail.error} onRetry={() => detail.refetch()} context="Документ заказа" />}
      {bundle && detail.data && <OrderDetail order={detail.data} bundle={bundle} />}
    </>
  );
}

function ImportError({ error }: { error: unknown }) {
  const fields = asApiError(error).fieldErrors;
  const rows = fields.flatMap(field => {
    const match = /^rows\.(\d+)\.(.+)$/.exec(field.field);
    return match ? [{ ...field, row: match[1] }] : [];
  });
  if (!rows.length) return <ErrorState error={error} context="Импорт ведомости" />;
  return (
    <div className="state state-error" role="alert">
      <div className="state-body">
        <strong>Исправьте строки CSV и загрузите ведомость снова</strong>
        <ul className="field-error-list">
          {rows.map(({ row, field, name, message }, index) => (
            <li key={`${field}-${index}`}>Строка {row} · {fieldLabel(name)} · {message}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function ReviewStatus({ required }: { required: boolean }) {
  return <StatusBadge tone={required ? 'warn' : 'ok'}>{required ? 'Требует сверки' : 'Суммы совпадают'}</StatusBadge>;
}

function quantity(value: string | null, unit: string) {
  if (value === null) return 'нет данных';
  const area = /^(м2|м²|m2|m²)$/i.test(unit);
  const pieces = /^(шт[.]?|pcs)$/i.test(unit);
  const label = area ? 'м²' : pieces ? 'шт.' : unit;
  return `${formatMoney(value, { currency: false })} ${label}`.trim();
}

function OrderDetail({ order, bundle }: { order: DocumentOrderDetail; bundle: DocumentOrderBundle }) {
  const title = `Заказ № ${order.order_no}`;
  return (
    <Panel title={title} subtitle={[order.customer, order.manager].filter(Boolean).join(' · ')}
      actions={<ReviewStatus required={order.review_required} />}>
      <div className="metrics-row">
        <Metric label="Сумма по расчёту" value={formatMoney(order.computed_total_tg)} />
        <Metric label="Сумма в документе" value={formatMoney(order.declared_total_tg)} />
        <Metric label="Позиций" value={formatInt(order.line_count)} />
      </div>
      {order.warnings.length > 0 && <ul className="field-error-list">{order.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>}
      <TableWrap label={`Позиции заказа № ${order.order_no}`}>
        <table className="table compact">
          <thead><tr>
            <th scope="col">Поз.</th><th scope="col">Наименование</th><th scope="col">Количество</th>
            <th scope="col" className="num">Ставка за единицу</th>
            <th scope="col" className="num">Сумма по расчёту</th>
            <th scope="col" className="num">Сумма в документе</th>
          </tr></thead>
          <tbody>{order.lines.map(line => <OrderLine key={line.source_row} line={line} />)}</tbody>
        </table>
      </TableWrap>
      <Details summary="Источник и база знаний">
        <KeyValue items={[
          ['Исходный CSV', bundle.source_filename],
          ['Правила расчёта', <code className="mono pre">{bundle.calculation_policy}</code>],
          ['SHA-256 файла', <code className="mono pre">{order.source_sha256}</code>],
          ['Версия базы знаний', <code className="mono pre">{order.kb_version}</code>],
        ]} />
      </Details>
    </Panel>
  );
}

const PRICE_SOURCE_LABEL: Record<DocumentOrderLine['price_source'], string> = {
  kb: 'По базе знаний',
  document: 'Из ведомости',
  kb_edge: 'Кромка по базе знаний',
  document_policy: 'По правилу документа',
  unresolved: 'Ставка требует сверки',
};

function OrderLine({ line }: { line: DocumentOrderLine }) {
  const calculatedQuantity = quantity(line.computed_qty, line.unit);
  const pieces = line.pieces > 0 ? `${formatInt(line.pieces)} шт.` : null;
  const priceSource = PRICE_SOURCE_LABEL[line.price_source] ?? 'Ставка требует сверки';
  return (
    <tr>
      <th scope="row">{line.line}</th>
      <td>
        <strong>{line.item}</strong>
        {line.height_mm && line.width_mm && (
          <div className="small muted">{quantity(line.height_mm, '')} × {quantity(line.width_mm, 'мм')}</div>
        )}
        {line.warnings.length > 0 && <ul className="field-error-list">{line.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>}
        <Details summary="Данные строки">
          <KeyValue items={[
            ['Код позиции', line.code || 'нет данных'],
            ['Строка CSV', line.source_row],
            ['Основание ставки', priceSource],
            ['Правило ставки', line.price_basis || 'нет данных'],
            ['Подтверждение', line.evidence_ref || 'нет данных'],
            ...(line.material_source_row === null ? [] : [['Связанная строка материала', line.material_source_row] as [string, number]]),
          ]} />
        </Details>
      </td>
      <td>
        {pieces && pieces !== calculatedQuantity && <strong>{pieces}</strong>}
        <div>{calculatedQuantity}</div>
        {line.area_per_piece_m2 && <div className="small muted">{quantity(line.area_per_piece_m2, 'м²')} за деталь</div>}
        {line.perimeter_per_piece_m && <div className="small muted">{quantity(line.perimeter_per_piece_m, 'м')} по краю детали</div>}
        <div className="small muted">В документе {quantity(line.declared_qty, line.unit)}</div>
      </td>
      <td className="num">
        {line.edge_rate_per_m_tg ? `${formatMoney(line.edge_rate_per_m_tg)}/м` : formatMoney(line.computed_price_tg)}
        <div className="small muted">{priceSource}</div>
        <div className="small muted">В документе {formatMoney(line.declared_price_tg)}</div>
      </td>
      <td className="num">{formatMoney(line.computed_sum_tg)}</td>
      <td className="num">{formatMoney(line.declared_sum_tg)}</td>
    </tr>
  );
}
