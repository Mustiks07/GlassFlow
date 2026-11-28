import type { ReactNode } from 'react';
import type { Dataset } from '../../api/types';
import { ErrorState, LoadingState } from '../../ui/kit';
import { DatasetStart } from './DatasetStart';
import { useCurrentDataset } from './dataset';

/** Every domain screen is scoped to an explicitly selected dataset. */
export function RequireDataset({ children }: { children: (dataset: Dataset) => ReactNode }) {
  const { dataset, datasets, missing } = useCurrentDataset();
  if (datasets.isLoading) return <LoadingState label="Загружаем наборы данных…" />;
  if (datasets.isError) return <ErrorState error={datasets.error} onRetry={() => datasets.refetch()} context="Список наборов" />;
  if (!dataset) return <DatasetStart missing={missing} />;
  return <>{children(dataset)}</>;
}
