/**
 * One function per API operation. Names follow docs/architecture/API_OPERATIONS.md.
 * Every domain call carries dataset_id explicitly. Mutations that the contract marks
 * as confirm/commit/consume/export require an idempotency key from the caller.
 */
import type { ApiClient } from './client';
import type * as T from './types';

const enc = encodeURIComponent;

export function createEndpoints(api: ApiClient) {
  return {
    // ----- platform -----
    health: (signal?: AbortSignal) => api.get<T.Health>('/health', { signal, timeoutMs: 8_000 }),
    ready: (signal?: AbortSignal) => api.get<T.Readiness>('/ready', { signal, timeoutMs: 8_000 }),
    listDatasets: (signal?: AbortSignal) => api.get<T.Dataset[]>('/datasets', { signal, query: { limit: 200 } }),
    getDataset: (datasetId: string, signal?: AbortSignal) => api.get<T.Dataset>(`/datasets/${enc(datasetId)}`, { signal }),
    createWorkingCopy: (datasetId: string, name: string, idempotencyKey: string) =>
      api.post<T.Dataset>(`/datasets/${enc(datasetId)}/working-copy`, { name }, { idempotencyKey }),
    previewImport: (files: File[]) => {
      const form = new FormData();
      for (const file of files) form.append('files', file, file.name);
      return api.request<T.ImportPreview>('POST', '/imports/preview', { form, timeoutMs: 120_000 }).then(result => result.data);
    },
    commitImport: (importId: string, body: T.ImportCommit, idempotencyKey: string) =>
      api.post<T.Dataset>(`/imports/${enc(importId)}/commit`, body, { idempotencyKey }),

    importDocumentOrders: async (datasetId: string, file: File, idempotencyKey: string) => {
      const form = new FormData();
      form.append('dataset_id', datasetId);
      form.append('file', file, file.name);
      return (await api.request<T.DocumentOrderBundle>('POST', '/document-orders/import', {
        form, idempotencyKey, timeoutMs: 60_000,
      })).data;
    },
    listDocumentOrderBundles: (datasetId: string, signal?: AbortSignal) =>
      api.get<T.DocumentOrderBundle[]>('/document-orders/bundles', { signal, query: { dataset_id: datasetId } }),
    listDocumentOrders: (datasetId: string, bundleId: string, search: string, signal?: AbortSignal) =>
      api.get<T.DocumentOrderSummary[]>('/document-orders', { signal, query: { dataset_id: datasetId, bundle_id: bundleId, search } }),
    getDocumentOrder: (datasetId: string, bundleId: string, orderNo: string, signal?: AbortSignal) =>
      api.get<T.DocumentOrderDetail>(`/document-orders/bundles/${enc(bundleId)}/orders/${enc(orderNo)}`, { signal, query: { dataset_id: datasetId } }),

    getJob: (jobId: string, signal?: AbortSignal) => api.get<T.Job>(`/jobs/${enc(jobId)}`, { signal }),
    cancelJob: (jobId: string, datasetId: string) =>
      api.post<T.Job>(`/jobs/${enc(jobId)}/cancel`, undefined, { query: { dataset_id: datasetId } }),

    createRun: (body: T.RunRequest, idempotencyKey: string) => api.post<T.Job>('/runs', body, { idempotencyKey }),
    getRun: (runId: string, signal?: AbortSignal) => api.get<T.RunView>(`/runs/${enc(runId)}`, { signal }),
    listRuns: (datasetId: string, signal?: AbortSignal) => api.get<T.DatasetRuns>(`/datasets/${enc(datasetId)}/runs`, { signal }),
    startQualityProof: (planId: string, body: T.AreaProofJobRequest, idempotencyKey: string) =>
      api.post<T.Job>(`/plans/${enc(planId)}/quality-certificate/jobs`, body, { idempotencyKey }),
    startScenarioQualityProof: (scenarioId: string, body: T.AreaProofJobRequest, idempotencyKey: string) =>
      api.post<T.Job>(`/cutting/scenarios/${enc(scenarioId)}/quality-certificate/jobs`, body, { idempotencyKey }),
    exportRun: (runId: string, idempotencyKey: string) =>
      api.post<T.ExportResult>(`/runs/${enc(runId)}/export`, undefined, { idempotencyKey, timeoutMs: 120_000 }),

    getSettings: (signal?: AbortSignal) => api.get<T.AISettings>('/settings', { signal }),
    updateSettings: (body: T.SettingsUpdate) => api.patch<T.AISettings>('/settings', body),
    checkAi: () => api.post<T.AICheckResult>('/settings/ai/check', {}, { timeoutMs: 60_000 }),
    backup: (idempotencyKey: string) => api.post<T.BackupInfo>('/system/backup', undefined, { idempotencyKey }),
    listBackups: (signal?: AbortSignal) => api.get<T.BackupInfo[]>('/system/backups', { signal }),
    restore: (backupId: string, idempotencyKey: string) =>
      api.post<{ restored: boolean; previous_backup_id?: string }>(
        '/system/restore',
        { backup_id: backupId, confirm_replace: true },
        { idempotencyKey },
      ),
    shutdown: () => api.post<{ status: string; restart_required?: boolean }>('/system/shutdown'),
    journal: (signal?: AbortSignal) => api.get<T.JournalEntry[]>('/system/journal', { signal }),

    // ----- cutting (Claude 2, 5897472) -----
    listRemnants: async (datasetId: string, signal?: AbortSignal) => {
      const all: T.Remnant[] = [];
      const seen = new Set<string>();
      for (let offset = 0; ; offset += 200) {
        const page = await api.get<T.Remnant[]>('/remnants', { signal, query: { dataset_id: datasetId, limit: 200, offset } });
        for (const remnant of page) {
          if (seen.has(remnant.remnant_id)) throw new Error('Склад изменился или повторил страницу. Обновите список перед выбором куска.');
          seen.add(remnant.remnant_id);
        }
        all.push(...page);
        if (page.length < 200) return all;
      }
    },
    addRemnant: (body: T.NewRemnant, idempotencyKey: string) => api.post<T.Remnant>('/remnants', body, { idempotencyKey }),
    measureRemnant: (remnantId: string, body: T.MeasurementUpdate, idempotencyKey: string) =>
      api.patch<T.ImpactReport>(`/remnants/${enc(remnantId)}/measurement`, body, { idempotencyKey }),
    consumeRemnant: (remnantId: string, body: T.ConsumeRequest, idempotencyKey: string) =>
      api.post<T.InventoryChange>(`/remnants/${enc(remnantId)}/consume`, body, { idempotencyKey }),
    withdrawRemnant: (remnantId: string, body: T.WithdrawRequest, idempotencyKey: string) =>
      api.post<T.InventoryChange>(`/remnants/${enc(remnantId)}/withdraw`, body, { idempotencyKey }),
    reserveRemnant: (remnantId: string, body: T.ReserveRequest, idempotencyKey: string) =>
      api.post<T.InventoryChange>(`/remnants/${enc(remnantId)}/reserve`, body, { idempotencyKey }),
    solveInput: (datasetId: string, signal?: AbortSignal) =>
      api.post<T.SolveInputView>('/cutting/solve-input', { dataset_id: datasetId }, { signal }),
    impact: (body: { dataset_id: string; remnant_id: string; change: 'exclude' | 'measurement'; dimensions?: T.Dimensions | null; plan_id?: string | null }) =>
      api.post<T.ImpactReport>('/cutting/impact', body),
    listPlans: (datasetId: string, signal?: AbortSignal) =>
      api.get<T.PlanSummary[]>('/plans', { signal, query: { dataset_id: datasetId, limit: 200 } }),
    findCandidates: (body: T.FindRequest, signal?: AbortSignal) => api.post<T.Candidates>('/cutting/candidates', body, { signal }),
    solve: (body: T.SolveRequest, idempotencyKey: string) => api.post<T.Job>('/cutting/solve', body, { idempotencyKey }),
    getPlan: (planId: string, datasetId: string, signal?: AbortSignal) =>
      api.get<T.CutPlan>(`/plans/${enc(planId)}`, { signal, query: { dataset_id: datasetId } }),
    draftPlan: (planId: string, body: T.DraftRequest) => api.post<T.DraftResult>(`/plans/${enc(planId)}/draft`, body),
    validatePlan: (planId: string, datasetId: string, revision?: number) =>
      api.post<T.ValidationResult>(`/plans/${enc(planId)}/validate`, undefined, { query: { dataset_id: datasetId, revision } }),
    commitPlan: (planId: string, body: T.CommitPlan, idempotencyKey: string) =>
      api.post<T.CommitResult>(`/plans/${enc(planId)}/commit`, body, { idempotencyKey }),
    comparePlans: (body: { dataset_id: string; base: T.PlanRef; candidate: T.PlanRef }) => api.post<T.PlanComparison>('/plans/compare', body),
    freeRemnants: (planId: string, datasetId: string, signal?: AbortSignal) =>
      api.get<T.FreeRemnantsCheck>(`/plans/${enc(planId)}/free-remnants`, { signal, query: { dataset_id: datasetId } }),

    // ----- intelligence (Claude 3) -----
    listCatalog: (datasetId: string, kbVersion: string, signal?: AbortSignal) =>
      api.get<T.CatalogProduct[]>('/catalog', { signal, query: { dataset_id: datasetId, kb_version: kbVersion } }),
    calculateQuote: (body: T.QuoteRequest) => api.post<T.Quote>('/quotes', body),
    getQuote: (quoteId: string, datasetId: string, signal?: AbortSignal) =>
      api.get<T.Quote>(`/quotes/${enc(quoteId)}`, { signal, query: { dataset_id: datasetId } }),
    reviseQuote: (quoteId: string, body: T.QuoteReviseRequest, idempotencyKey: string) =>
      api.post<T.Quote>(`/quotes/${enc(quoteId)}/revise`, body, { idempotencyKey }),
    confirmQuote: (quoteId: string, body: T.QuoteConfirmRequest, idempotencyKey: string) =>
      api.post<T.Quote>(`/quotes/${enc(quoteId)}/confirm`, body, { idempotencyKey }),
    assistantTurn: (body: T.AssistantTurn, signal?: AbortSignal) =>
      api.post<T.AssistantReply>('/assistant/turns', body, { signal, timeoutMs: 45_000 }),
    getConversation: (conversationId: string, datasetId: string, signal?: AbortSignal) =>
      api.get<T.Conversation>(`/assistant/conversations/${enc(conversationId)}`, { signal, query: { dataset_id: datasetId } }),
    checkDialog: (body: T.DialogRequest) => api.post<T.DialogVerdict>('/quality/check', body, { timeoutMs: 45_000 }),

    // ----- CRM & analytics (GPT Pro) -----
    rank: (body: T.RankRequest) => api.post<T.Ranking>('/crm/rank', body),
    applications: (datasetId: string, query: { client_id?: string; offset?: number; limit?: number }, signal?: AbortSignal) =>
      api.get<T.ApplicationsPage>('/crm/applications', { signal, query: { dataset_id: datasetId, ...query } }),
    listReminders: (datasetId: string, signal?: AbortSignal) =>
      api.get<T.Reminder[]>('/crm/reminders', { signal, query: { dataset_id: datasetId, limit: 200 } }),
    getReminder: (reminderId: string, datasetId: string, signal?: AbortSignal) =>
      api.get<T.Reminder>(`/crm/reminders/${enc(reminderId)}`, { signal, query: { dataset_id: datasetId } }),
    createReminder: (body: T.ReminderRequest, idempotencyKey: string) =>
      api.post<T.Reminder>('/crm/reminders', body, { idempotencyKey }),
    updateReminder: (reminderId: string, body: T.ReminderUpdate, idempotencyKey: string) =>
      api.patch<T.Reminder>(`/crm/reminders/${enc(reminderId)}`, body, { idempotencyKey }),
    confirmReminder: (reminderId: string, body: T.VersionAction, idempotencyKey: string) =>
      api.post<T.Reminder>(`/crm/reminders/${enc(reminderId)}/confirm`, body, { idempotencyKey }),
    cancelReminder: (reminderId: string, body: T.VersionAction, idempotencyKey: string) =>
      api.post<T.Reminder>(`/crm/reminders/${enc(reminderId)}/cancel`, body, { idempotencyKey }),
    managerMetrics: (
      datasetId: string,
      filters: { manager?: string; product_group?: string; channel?: string; client_type?: string; day_from?: number; day_to?: number },
      signal?: AbortSignal,
    ) => api.get<T.ManagerMetrics[]>('/analytics/managers', { signal, query: { dataset_id: datasetId, ...filters } }),

    // ----- sales (GPT Pro) -----
    listBuyerRegistries: (datasetId: string, signal?: AbortSignal) =>
      api.get<T.BuyerRegistry[]>('/buyers/registries', { signal, query: { dataset_id: datasetId } }),
    listBuyers: async (datasetId: string, version: string, signal?: AbortSignal) => {
      const all: T.Buyer[] = [];
      for (let offset = 0; offset < 2000; offset += 200) {
        const page = await api.get<T.Buyer[]>('/buyers', { signal, query: { dataset_id: datasetId, version, offset, limit: 200 } });
        all.push(...page);
        if (page.length < 200) break;
      }
      return all;
    },
    importBuyers: (datasetId: string, csv: File, evidence: File, idempotencyKey: string) => {
      const form = new FormData();
      form.append('file', csv, csv.name);
      form.append('evidence', evidence, evidence.name);
      return api.request<Record<string, unknown>>('POST', '/buyers/import', { form, idempotencyKey, query: { dataset_id: datasetId } }).then(r => r.data);
    },
    createSaleCards: (body: T.CardsRequest, idempotencyKey: string) =>
      api.post<T.SaleCard[]>('/sale-cards', body, { idempotencyKey }),
    listSaleCards: (datasetId: string, signal?: AbortSignal) =>
      api.get<T.SaleCard[]>('/sale-cards', { signal, query: { dataset_id: datasetId } }),
    recheckSaleCard: (cardId: string, datasetId: string) =>
      api.post<T.SaleCard>(`/sale-cards/${enc(cardId)}/recheck`, undefined, { query: { dataset_id: datasetId } }),
    updateSaleCard: (cardId: string, body: T.CardUpdate, idempotencyKey: string) =>
      api.patch<T.SaleCard>(`/sale-cards/${enc(cardId)}`, body, { idempotencyKey }),
    exportSaleCards: (body: T.SaleCardsExportRequest) =>
      api.post<Blob>('/sale-cards/export', body, { validate: value => value instanceof Blob }),
  };
}

export type Endpoints = ReturnType<typeof createEndpoints>;
