import {useQuery} from '@tanstack/react-query';
import type {components} from '../../../../../packages/contracts/schema';
import {useApi} from '../../api/context';
import {Details, ErrorState} from '../../ui/kit';
import {humanActor} from '../../ui/human';

/** Read the immutable receipt after reload, rather than inferring return from current stock. */
export function MaterialUseReceiptSummary({datasetId, usageId}: {datasetId: string; usageId: string}) {
  const {client} = useApi();
  const receipt = useQuery({queryKey: ['material-use-receipt', datasetId, usageId], queryFn: () => client.get<components['schemas']['MaterialUseRecord']>(`/material-use/${encodeURIComponent(usageId)}`, {query: {dataset_id: datasetId}})});
  const returned = receipt.data?.receipt.released_unused_remnant_ids ?? [];
  return <>{returned.length > 0 && <><p role="status">Без обработки возвращены на склад: {returned.join(', ')}. Сохранено подтверждение проверки. Ответственный: {humanActor(receipt.data?.operator)}. Текущий статус куска проверяйте на складе.</p><Details summary="Сведения о сотруднике для поддержки"><p>Идентификатор сотрудника: {receipt.data?.operator}</p></Details></>}{receipt.error != null && <ErrorState error={receipt.error} />}</>;
}
