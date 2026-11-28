import {expect, it} from 'vitest';
import {makeApi} from '../api/context';
import type {Transport} from '../api/transport';

it('keeps pieces beyond the first 200 visible instead of silently truncating the stock', async () => {
  const offsets: number[] = [];
  const transport: Transport = {kind: 'http', request: async request => {
    const offset = Number(request.query?.offset ?? 0); offsets.push(offset);
    return {status: 200, headers: {}, body: Array.from({length: offset === 0 ? 200 : 3}, (_, index) => ({
      dataset_id: 'changed-large-stock', remnant_id: `piece-${offset + index}`, material_id: 'new-material',
      dimensions: {length_mm: 400, width_mm: 300}, defect: false, location_raw: 'Стеллаж проверки', status: 'available',
    }))};
  }};
  const rows = await makeApi(transport).api.listRemnants('changed-large-stock');
  expect(rows).toHaveLength(203); expect(rows.at(-1)?.remnant_id).toBe('piece-202'); expect(offsets).toEqual([0, 200]);
});

it('rejects a repeated page rather than duplicating inventory or looping forever', async () => {
  const transport: Transport = {kind: 'http', request: async () => ({status: 200, headers: {}, body:
    Array.from({length: 200}, (_, index) => ({remnant_id: `same-${index}`})),
  })};
  await expect(makeApi(transport).api.listRemnants('changed-large-stock')).rejects.toThrow(/повторил страницу/);
});
