/** Employee-facing labels. Machine values remain in API requests and diagnostics. */
export const FIELD_LABELS: Record<string, string> = {
  dataset_id: 'Набор данных', name: 'Название', customer_id: 'Заказчик', customer_ref: 'Заказчик',
  dimensions: 'Размеры', length_mm: 'Длина', width_mm: 'Ширина', quantity: 'Количество',
  material_id: 'Материал', catalog_product_id: 'Товар', processing: 'Обработка', sides: 'Стороны обработки',
  expected_version: 'Версия записи', expected_revision: 'Версия расчёта', revision: 'Версия',
  operator: 'Сотрудник', owner: 'Ответственный', confirmed_by: 'Кто подтверждает',
  remnant_id: 'Кусок', plan_id: 'План раскроя', file: 'Файл', files: 'Файлы', due_at: 'Срок',
  monthly_budget_tg: 'Денежный бюджет', quota_token_budget: 'Лимит включённой квоты',
  model_id: 'Модель', provider: 'Сервис ИИ', gateway_url: 'Адрес шлюза', api_key: 'Ключ доступа',
  active_seconds: 'Активное время', result_ref: 'Ссылка на результат', input_hash: 'Входные данные',
  total_budget_seconds: 'Общий бюджет времени', export_reserve_seconds: 'Резерв на проверку и экспорт',
  price_basis: 'Единица расчёта цены', price_meaning: 'Основание цены', unit: 'Единица',
  kb_version: 'Версия базы знаний', catalog_price_type: 'Единица цены', confirmed_parameters: 'Подтверждённые параметры',
  defect: 'Наличие дефекта', receipt_ref: 'Документ поступления', format_id: 'Название формата',
  price_per_sheet_tg: 'Цена целого листа', evidence_basis: 'Источник формата',
  human_confirmed_inspection: 'Подтверждение осмотра', inspections: 'Осмотр поступивших листов',
  execution_ref: 'Фактическое исполнение', execution_version: 'Версия исполнения',
  x_mm: 'Отступ слева', y_mm: 'Отступ снизу', children: 'Дочерние остатки',
  measurement_interval: 'Диапазон замера', low: 'Нижняя граница', high: 'Верхняя граница',
  assumed_saved_seconds: 'Предполагаемая разница времени', labor_assumption_basis: 'Основание предположения о времени',
  goal: 'Цель работы', step_id: 'Шаг плана', operator_basis: 'Основание диапазона замера',
  return_untouched_remnants: 'Необработанные куски для возврата', untouched_return_confirmed: 'Проверка возврата на склад',
  discrepancy_reason: 'Причина расхождения', completed_operations: 'Выполненные операции',
  equipment_ref: 'Оборудование или технологический профиль', kerf_mm: 'Модельные потери на рез',
  candidate_id: 'Выбранный полный вариант', expected_scenario_version: 'Версия сравнения вариантов',
  compare_variants: 'Сравнение полных вариантов', proposal_ref: 'Принятое предложение шагов',
};
export function fieldLabel(name: string): string { return FIELD_LABELS[name] ?? 'Поле формы'; }

/** Known application identities are roles, not invented employee names. Requests keep their exact IDs. */
export function humanActor(actor?: string | null): string {
  if (!actor) return 'Сотрудник не указан';
  return ({system: 'Приложение', 'local-manager': 'Менеджер'} as Record<string, string>)[actor] ?? actor;
}

export function humanText(text: string | null | undefined, fallback = 'Требуется проверка данных.'): string {
  if (text && /evaluation\/служебный файл исключен из runtime/.test(text)) return 'Файл с эталонными ответами исключён из рабочих данных.';
  if (!text || !/[А-Яа-яЁё]/.test(text) || /[{}]|Traceback|\b(?:SELECT|INSERT|TypeError|KeyError|AssertionError)\b/.test(text)) return fallback;
  return text.replace(/\bNEW\b/g, 'нового материала');
}

export function stageLabel(stage?: string): string {
  if (stage?.startsWith('scenario_')) return `Сравнение вариантов: ${stageLabel(stage.slice('scenario_'.length)).toLocaleLowerCase('ru-RU')}`;
  const labels: Record<string, string> = {
    queued: 'В очереди', running: 'Выполняется', starting: 'Подготовка', completed: 'Готово',
    failed: 'Не завершено из-за ошибки', cancelled: 'Остановлено', interrupted: 'Прервано перезапуском',
    preparing: 'Подготовка данных', validating: 'Проверка результата', exporting: 'Сохранение файлов',
    solving: 'Поиск раскроя', greedy: 'Первый допустимый раскрой', improving: 'Улучшение раскроя',
    baseline: 'Первый полный комплект', cards: 'Подготовка карточек', quality: 'Проверка диалогов',
    assistant: 'Ответы на вопросы', crm: 'Отбор заявок', budget_expired: 'Время прогона истекло',
    'cutting.scenarios': 'Расчёт полных вариантов', scenarios: 'Сравнение полных вариантов',
    recovery: 'Восстановление после изменений', recovery_scenarios: 'Поиск вариантов восстановления',
    partial: 'Подтверждена часть операций', production: 'Проверка производственной программы',
  };
  return labels[stage ?? ''] ?? humanText(stage, 'Выполнение задания');
}

export function errorAction(code?: string | null): string {
  if (!code) return '—';
  if (/BUDGET|DEADLINE|TIMEOUT/.test(code)) return 'Время истекло. Проверьте сохранённый результат или задайте новый бюджет.';
  if (/STALE|VERSION|CONTEXT_CHANGED/.test(code)) return 'Данные изменились. Обновите запись и повторите проверку.';
  if (/QUOTA|RATE|429/.test(code)) return 'Достигнут лимит сервиса. Повторите позже или проверьте доступную квоту.';
  if (/CANCEL|INTERRUPT/.test(code)) return 'Выполнение остановлено. Сохранённые результаты доступны.';
  if (/INVALID|UNVERIFIED|REVIEW|CHECKPOINT/.test(code)) return 'Результат не прошёл проверку. Проверьте данные перед повтором.';
  return 'Не удалось завершить действие. Повторите проверку; если ошибка сохраняется, передайте подробности поддержке.';
}
