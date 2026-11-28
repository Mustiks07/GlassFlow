import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BellPlus, CheckCircle2, XCircle } from 'lucide-react';
import { useState } from 'react';
import { newIdempotencyKey } from '../../api/client';
import { useApi } from '../../api/context';
import { asApiError } from '../../api/errors';
import type { Dataset, Quote, Reminder } from '../../api/types';
import { formatDateTime, formatDims } from '../../lib/format';
import { useAppStore, useReminderDraft, type ReminderDraft } from '../../state/store';
import { Button, ConfirmDialog, Details, ErrorState, Field, SideDialog, StatusBadge, type Tone } from '../../ui/kit';
import { humanText } from '../../ui/human';

export const REMINDER_STATE: Record<Reminder['state'], { label: string; tone: Tone }> = {
  draft: { label: 'Черновик', tone: 'neutral' },
  scheduled: { label: 'Запланировано', tone: 'info' },
  due: { label: 'Срок наступил', tone: 'warn' },
  done: { label: 'Выполнено', tone: 'ok' },
  cancelled: { label: 'Отменено', tone: 'neutral' },
  stale: { label: 'Устарело', tone: 'stale' },
};

export const SUBJECT_LABEL: Record<ReminderDraft['subjectType'], string> = {
  interest: 'Уточнить интерес по товарной группе',
  quote_example: 'Предложить расчет (пример аналогичного предложения)',
  specific_remnant: 'Предложить конкретный свободный остаток',
};

const ACTIVE: Reminder['state'][] = ['draft', 'scheduled', 'due'];

/** datetime-local (Asia/Qyzylorda, UTC+05:00) → ISO with explicit offset. */
export function localToIso(value: string): string | null {
  if (!value) return null;
  return `${value.length === 16 ? `${value}:00` : value}+05:00`;
}

export function ReminderEditor({
  dataset,
  candidateApps,
  customerId,
  presetSubject,
  onCreated,
}: {
  dataset: Dataset;
  /** app_ids of the selected recipient that may be cited as the basis. */
  candidateApps: string[];
  /** Customer of the current quote (different role; never changed by this form). */
  customerId?: string | null;
  presetSubject?: { type: ReminderDraft['subjectType']; ref: string; version: number | null } | null;
  onCreated?: (reminder: Reminder) => void;
}) {
  const { api, client } = useApi();
  const queryClient = useQueryClient();
  const draft = useReminderDraft(dataset.dataset_id);
  const update = useAppStore(state => state.updateReminderDraft);
  const [createKey, setCreateKey] = useState(newIdempotencyKey);
  const [touched, setTouched] = useState(false);
  const patch = (value: Partial<ReminderDraft>) => update(dataset.dataset_id, value);
  const savedQuotes = useQuery({ queryKey: ['reminder-subject-quotes', dataset.dataset_id],
    enabled: draft.subjectType !== 'interest', staleTime: 0,
    queryFn: () => client.get<Quote[]>('/crm/subject-quotes', { query: { dataset_id: dataset.dataset_id } }) });
  const quoteId = draft.subjectType === 'quote_example' ? draft.subjectRef : draft.compatibilityRef;
  const selectedQuote = savedQuotes.data?.find(q => q.quote_id === quoteId);
  const matched = useQuery({ queryKey: ['reminder-candidates', dataset.dataset_id, quoteId, selectedQuote?.revision],
    enabled: draft.subjectType === 'specific_remnant' && Boolean(selectedQuote?.material_id && selectedQuote.dimensions && !selectedQuote.stale),
    staleTime: 0,
    queryFn: () => api.findCandidates({ dataset_id: dataset.dataset_id, material_id: selectedQuote!.material_id!,
      dimensions: selectedQuote!.dimensions!, quantity: selectedQuote!.quantity ?? 1, inventory_mode: 'free_whole_remnants' }) });
  const pieces = [...new Map((matched.data?.candidates ?? []).filter(candidate =>
    (selectedQuote?.quantity ?? 1) === 1 || (matched.data?.candidates.filter(c => c.remnant_id === candidate.remnant_id).length ?? 0) >= (selectedQuote?.quantity ?? 1)
  ).map(c => [c.remnant_id, c])).values()];

  const reminders = useQuery({
    queryKey: ['reminders', dataset.dataset_id],
    queryFn: ({ signal }) => api.listReminders(dataset.dataset_id, signal),
    staleTime: 0,
  });
  const duplicates = (reminders.data ?? []).filter(item => item.recipient_client_id === draft.recipientClientId && ACTIVE.includes(item.state));

  const errors: Partial<Record<string, string>> = {};
  if (!draft.recipientClientId.trim()) errors.recipient = 'Выберите адресата';
  if (draft.sourceAppIds.length === 0) errors.apps = 'Отметьте хотя бы одну исходную заявку — основание выбора';
  if (!draft.owner.trim()) errors.owner = 'Укажите ответственного';
  if (!draft.dueAt) errors.due = 'Срок вводит менеджер (учебный день_года не превращается в дату)';
  if (draft.subjectType !== 'interest' && !draft.subjectRef.trim()) errors.subject = 'Укажите номер расчета или куска';
  if (draft.subjectType === 'interest' && !draft.subjectRef.trim()) errors.subject = 'Укажите товарную группу';
  if (draft.subjectType !== 'interest' && (!selectedQuote || selectedQuote.stale || ['cancelled', 'superseded'].includes(selectedQuote.status))) errors.compatibility = 'Выберите актуальный сохранённый расчёт';
  if (draft.subjectType === 'specific_remnant' && (!draft.compatibilityRef || !draft.compatibilityVersion || !pieces.some(p => p.remnant_id === draft.subjectRef && String(p.remnant_version) === draft.subjectVersion))) errors.subject = 'Выберите свободный кусок из актуального подбора';

  const create = useMutation({
    mutationFn: () =>
      api.createReminder(
        {
          dataset_id: dataset.dataset_id,
          recipient_client_id: draft.recipientClientId.trim(),
          source_app_ids: draft.sourceAppIds,
          subject_type: draft.subjectType,
          subject_ref: draft.subjectRef.trim() || null,
          subject_version: draft.subjectVersion ? Number(draft.subjectVersion) : null,
          compatibility_ref: draft.subjectType === 'specific_remnant' ? draft.compatibilityRef : null,
          compatibility_version: draft.subjectType === 'specific_remnant' ? Number(draft.compatibilityVersion) : null,
          due_at: localToIso(draft.dueAt),
          owner: draft.owner.trim(),
          text: draft.text,
        },
        createKey,
      ),
    onSuccess: reminder => {
      queryClient.invalidateQueries({ queryKey: ['reminders', dataset.dataset_id] });
      setCreateKey(newIdempotencyKey());
      setTouched(false);
      // Keep the chosen recipient and basis so the manager sees the result in context; clear only the subject.
      patch({ subjectRef: '', subjectVersion: '', compatibilityRef: '', compatibilityVersion: '', text: '' });
      onCreated?.(reminder);
    },
    onError: () => {
      queryClient.invalidateQueries({ queryKey: ['reminder-candidates', dataset.dataset_id] });
      queryClient.invalidateQueries({ queryKey: ['reminder-subject-quotes', dataset.dataset_id] });
    },
  });
  const show = (name: string) => (touched ? errors[name] : undefined);
  const server = (name: string) => (create.error ? asApiError(create.error).fieldMessage(name) : undefined);

  return (
    <form
      className="stack"
      onSubmit={event => {
        event.preventDefault();
        setTouched(true);
        if (Object.keys(errors).length === 0) create.mutate();
      }}
      noValidate
    >
      {customerId !== undefined && (
        <p className="role-note small">
          Заказчик текущего предложения: <b>{customerId || 'не указан'}</b>. Адресат напоминания — отдельная роль; заказчик не меняется.
        </p>
      )}
      <div className="form-grid">
        <Field label="Код клиента — адресата напоминания" required error={show('recipient') ?? server('recipient_client_id')}>
          {props => <input {...props} value={draft.recipientClientId} onChange={event => patch({ recipientClientId: event.target.value, sourceAppIds: [] })} />}
        </Field>
        <Field label="Ответственный" required error={show('owner') ?? server('owner')}>
          {props => <input {...props} value={draft.owner} onChange={event => patch({ owner: event.target.value })} placeholder="M1…M5 или имя" />}
        </Field>
      </div>
      <fieldset className="fieldset">
        <legend>Основание: исходные заявки адресата</legend>
        {candidateApps.length === 0 ? (
          <p className="small muted">Выберите клиента в очереди, чтобы отметить его заявки.</p>
        ) : (
          <div className="row wrap">
            {candidateApps.map(appId => (
              <label key={appId} className="check mono">
                <input
                  type="checkbox"
                  checked={draft.sourceAppIds.includes(appId)}
                  onChange={event =>
                    patch({ sourceAppIds: event.target.checked ? [...draft.sourceAppIds, appId] : draft.sourceAppIds.filter(item => item !== appId) })
                  }
                />
                {appId}
              </label>
            ))}
          </div>
        )}
        {show('apps') && <small className="field-error">{show('apps')}</small>}
      </fieldset>
      <div className="form-grid">
        <Field label="Тип предмета">
          {props => (
            <select
              {...props}
              value={draft.subjectType}
              onChange={event => {
                const type = event.target.value as ReminderDraft['subjectType'];
                const preset = presetSubject && presetSubject.type === type ? presetSubject : null;
                patch({ subjectType: type, subjectRef: preset?.ref ?? '', subjectVersion: preset?.version?.toString() ?? '',
                  ...(type === 'specific_remnant' && presetSubject?.type === 'quote_example' ? {
                    compatibilityRef: presetSubject.ref, compatibilityVersion: String(presetSubject.version ?? '')
                  } : {}) });
              }}
            >
              {Object.entries(SUBJECT_LABEL).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          )}
        </Field>
        {draft.subjectType === 'interest' && <Field
          label="Товарная группа"
          required
          hint="Без обещания конкретного куска"
          error={show('subject') ?? server('subject_ref')}
        >
          {props => <input {...props} value={draft.subjectRef} onChange={event => patch({ subjectRef: event.target.value })} />}
        </Field>}
        {draft.subjectType !== 'interest' && <Field label={draft.subjectType === 'specific_remnant' ? 'Сохранённый расчёт для проверки совместимости' : 'Сохранённый расчёт-пример'} required error={show('compatibility')}>
          {props => <select {...props} value={quoteId ?? ''} onChange={event => {
            const selected = savedQuotes.data?.find(q => q.quote_id === event.target.value);
            patch(draft.subjectType === 'quote_example' ? { subjectRef: selected?.quote_id ?? '', subjectVersion: selected ? String(selected.revision) : '' } :
              { compatibilityRef: selected?.quote_id ?? '', compatibilityVersion: selected ? String(selected.revision) : '', subjectRef: '', subjectVersion: '' });
          }}><option value="">Выберите сохранённый расчёт</option>{savedQuotes.data?.map((q, index) => <option key={q.quote_id} value={q.quote_id} disabled={q.stale || ['cancelled', 'superseded'].includes(q.status)}>{index + 1}. {q.product_name ?? 'Расчёт'}{q.dimensions ? ` · ${formatDims(q.dimensions)}` : ''} · {q.quantity ?? '?'} шт · рев. {q.revision}{q.stale ? ' · устарел' : ''}</option>)}</select>}
        </Field>}
        {draft.subjectType === 'specific_remnant' && <Field label="Свободный совместимый кусок" required error={show('subject')} hint="Проверяется весь выбранный расчёт; резерв этим действием не создаётся.">
          {props => <select {...props} value={draft.subjectRef} disabled={!selectedQuote || matched.isFetching} onChange={event => {
            const piece = pieces.find(p => p.remnant_id === event.target.value);
            patch({ subjectRef: piece?.remnant_id ?? '', subjectVersion: piece ? String(piece.remnant_version) : '' });
          }}><option value="">{matched.isFetching ? 'Проверяем склад…' : 'Выберите подходящий свободный кусок'}</option>{pieces.map(p => <option key={p.remnant_id} value={p.remnant_id}>{p.remnant_id}{p.remnant_dimensions ? ` · ${formatDims(p.remnant_dimensions)}` : ''} · {p.location_raw || 'место не указано'}</option>)}</select>}
        </Field>}
        <Field label="Срок по местному времени" required hint="Время Астаны, UTC+5" error={show('due') ?? server('due_at')}>
          {props => <input {...props} type="datetime-local" value={draft.dueAt} onChange={event => patch({ dueAt: event.target.value })} />}
        </Field>
      </div>
      {savedQuotes.error && <ErrorState error={savedQuotes.error} onRetry={() => void savedQuotes.refetch()} />}
      {matched.error && <ErrorState error={matched.error} onRetry={() => void matched.refetch()} />}
      {draft.subjectType === 'specific_remnant' && selectedQuote && !matched.isFetching && pieces.length === 0 && <p role="status">Свободного куска для всего расчёта нет. Обновите подбор или выберите другой расчёт.</p>}
      <Field label="Короткий текст задачи">
        {props => <textarea {...props} rows={2} maxLength={4000} value={draft.text} onChange={event => patch({ text: event.target.value })} />}
      </Field>
      {duplicates.length > 0 && (
        <div className="state state-info">
          <div>
            <strong>У адресата уже есть активные задачи ({duplicates.length})</strong>
            <ul className="plain small">
              {duplicates.map(item => (
                <li key={item.reminder_id}>
                  {SUBJECT_LABEL[item.subject_type]} · {item.subject_type === 'quote_example' ? 'сохранённый расчёт' : item.subject_ref ?? '—'} · {REMINDER_STATE[item.state].label} · до {formatDateTime(item.due_at)}
                </li>
              ))}
            </ul>
            <p className="small muted">Отдельное обоснованное действие разрешено. Повтор того же предмета в активном периоде вернет существующую задачу.</p>
          </div>
        </div>
      )}
      <div className="row">
        <Button type="submit" variant="primary" icon={<BellPlus size={14} aria-hidden="true" />} busy={create.isPending}>
          Создать черновик напоминания
        </Button>
        <small className="muted">Локальная задача. Сообщения клиенту не отправляются.</small>
      </div>
      {create.error && <ErrorState error={create.error} context="Создание напоминания" />}
      {create.isSuccess && <><StatusBadge tone="info">Черновик создан. Подтвердите его в списке задач.</StatusBadge><Details summary="Номер напоминания для поддержки">{create.data.reminder_id}</Details></>}
    </form>
  );
}

/** Confirm / cancel / done actions with version checks and stale handling. */
export function ReminderActions({ dataset, reminder }: { dataset: Dataset; reminder: Reminder }) {
  const { api } = useApi();
  const queryClient = useQueryClient();
  const [action, setAction] = useState<'confirm' | 'cancel' | 'done' | null>(null);
  const [key, setKey] = useState(newIdempotencyKey);
  const [rebind, setRebind] = useState(false);
  const updateDraft = useAppStore(state => state.updateReminderDraft);
  const mutation = useMutation({
    mutationFn: (kind: 'confirm' | 'cancel' | 'done') => {
      const body = { dataset_id: dataset.dataset_id, expected_version: reminder.version };
      if (kind === 'confirm') return api.confirmReminder(reminder.reminder_id, body, key);
      if (kind === 'cancel') return api.cancelReminder(reminder.reminder_id, body, key);
      return api.updateReminder(reminder.reminder_id, { ...body, state: 'done' }, key);
    },
    onSuccess: () => {
      setAction(null);
      setKey(newIdempotencyKey());
      queryClient.invalidateQueries({ queryKey: ['reminders', dataset.dataset_id] });
    },
    onError: () => {
      setKey(newIdempotencyKey());
      queryClient.invalidateQueries({ queryKey: ['reminders', dataset.dataset_id] });
    },
  });
  const labels = {
    confirm: { title: 'Подтвердить напоминание', button: 'Запланировать', text: 'Задача станет запланированной. Сервер повторно проверит актуальность предмета.' },
    cancel: { title: 'Отменить напоминание', button: 'Отменить задачу', text: 'Задача перейдет в состояние «Отменено».' },
    done: { title: 'Отметить выполненным', button: 'Отметить выполненным', text: 'Закрытие задачи не записывает продажу и не меняет исходную метку возврата.' },
  };
  const canConfirm = reminder.state === 'draft';
  const canClose = reminder.state === 'scheduled' || reminder.state === 'due';
  const canCancel = reminder.state !== 'done' && reminder.state !== 'cancelled';
  return (
    <div className="row wrap">
      {reminder.state === 'stale' && <span className="small text-warn">{humanText(reminder.stale_reason, 'Предмет изменился. Обновите его и проверьте заново.')} — подтверждение заблокировано<Details summary="Причина изменения для поддержки">{reminder.stale_reason}</Details></span>}
      {reminder.state === 'stale' && <Button onClick={() => { updateDraft(dataset.dataset_id, {
        recipientClientId: reminder.recipient_client_id, sourceAppIds: reminder.source_app_ids,
        subjectType: reminder.subject_type, subjectRef: '', subjectVersion: '', compatibilityRef: '', compatibilityVersion: '',
        dueAt: '', owner: reminder.owner, text: reminder.text,
      }); setRebind(true); }}>Подобрать новый предмет</Button>}
      <SideDialog open={rebind} onOpenChange={setRebind} title="Новый актуальный предмет напоминания">
        <p>Выберите актуальный расчёт и свободный кусок. Будет создан новый черновик; прежняя устаревшая задача и её основание сохраняются в истории.</p>
        {rebind && <ReminderEditor dataset={dataset} candidateApps={reminder.source_app_ids} onCreated={() => setRebind(false)} />}
      </SideDialog>
      {canConfirm && (
        <Button variant="primary" icon={<CheckCircle2 size={14} aria-hidden="true" />} onClick={() => setAction('confirm')}>
          Подтвердить
        </Button>
      )}
      {canClose && <Button onClick={() => setAction('done')}>Выполнено</Button>}
      {canCancel && (
        <Button variant="ghost" icon={<XCircle size={14} aria-hidden="true" />} onClick={() => setAction('cancel')}>
          Отменить
        </Button>
      )}
      {action && (
        <ConfirmDialog
          open
          onOpenChange={open => {
            if (!open) {
              setAction(null);
              mutation.reset();
            }
          }}
          title={labels[action].title}
          action={labels[action].text}
          affected={[
            { label: 'Задача', value: <span>{reminder.text || SUBJECT_LABEL[reminder.subject_type]}<Details summary="Номер задачи для поддержки">{reminder.reminder_id}</Details></span> },
            { label: 'Адресат', value: reminder.recipient_client_id },
            { label: 'Предмет', value: <span>{SUBJECT_LABEL[reminder.subject_type]}{reminder.subject_ref && (reminder.subject_type === 'quote_example' ? <Details summary="Номер расчета-примера для поддержки">{reminder.subject_ref}</Details> : ` · ${reminder.subject_ref}`)}</span> },
            { label: 'Ожидаемая версия', value: String(reminder.version) },
          ]}
          confirmLabel={labels[action].button}
          onConfirm={() => mutation.mutate(action)}
          busy={mutation.isPending}
          error={mutation.error}
          danger={action === 'cancel'}
        />
      )}
    </div>
  );
}
