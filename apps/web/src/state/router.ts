/**
 * Hash routing: works with the static build served by FastAPI StaticFiles (no SPA
 * fallback needed) and survives refresh/restart. #/section[/sub][?query]
 */
import { useSyncExternalStore } from 'react';

export type Section = 'workplace' | 'orders' | 'economics' | 'cutting' | 'sales' | 'clients' | 'managers' | 'runs' | 'settings';

export const SECTIONS: { id: Section; label: string; short: string }[] = [
  { id: 'workplace', label: 'Заявка', short: 'Запрос и расчет' },
  { id: 'orders', label: 'Заказы и склад', short: 'Корзины, резерв и расход' },
  { id: 'clients', label: 'Клиенты', short: 'Напоминания и проверка ответов' },
  { id: 'cutting', label: 'Остатки и раскрой', short: 'Склад, схема, план' },
  { id: 'sales', label: 'Продажа остатков', short: 'Карточки и покупатели' },
  { id: 'managers', label: 'Менеджеры', short: 'M1–M5, семь показателей' },
  { id: 'economics', label: 'Экономика', short: 'Трудозамеры и эффект' },
  { id: 'runs', label: 'Прогоны и экспорт', short: 'Запуск и готовность файлов' },
  { id: 'settings', label: 'Настройки', short: 'Данные, AI, система' },
];

export interface Route {
  section: Section;
  sub: string | null;
  params: URLSearchParams;
}

function parse(hash: string): Route {
  const clean = hash.replace(/^#\/?/, '');
  const [pathPart, queryPart = ''] = clean.split('?');
  const [first, second] = pathPart.split('/');
  let section = (SECTIONS.find(item => item.id === first)?.id ?? 'workplace') as Section;
  const params = new URLSearchParams(queryPart);
  if (section === 'workplace') {
    if (params.get('tab') === 'basket' || params.has('basket_id') || params.has('order_id')) section = 'orders';
    if (params.get('tab') === 'economics') section = 'economics';
    if (params.get('tab') === 'quality') { section = 'clients'; params.set('tab', 'quality'); }
  }
  return { section, sub: second || null, params };
}

function subscribe(callback: () => void) {
  window.addEventListener('hashchange', callback);
  return () => window.removeEventListener('hashchange', callback);
}

let cachedHash = '';
let cachedRoute: Route = parse('');

function snapshot(): Route {
  const hash = window.location.hash;
  if (hash !== cachedHash) {
    cachedHash = hash;
    cachedRoute = parse(hash);
  }
  return cachedRoute;
}

export function useRoute(): Route {
  return useSyncExternalStore(subscribe, snapshot, snapshot);
}

export function href(section: Section, sub?: string | null, params?: Record<string, string>): string {
  const query = params ? new URLSearchParams(params).toString() : '';
  return `#/${section}${sub ? `/${sub}` : ''}${query ? `?${query}` : ''}`;
}

export function navigate(section: Section, sub?: string | null, params?: Record<string, string>) {
  window.location.hash = href(section, sub, params);
}
