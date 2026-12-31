import { useQuery } from '@tanstack/react-query';
import { getHealth } from './health';
import { queryKeys } from './queryKeys';

export function useHealthQuery() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: ({ signal }) => getHealth(signal),
    retry: false,
    staleTime: 30_000,
  });
}
