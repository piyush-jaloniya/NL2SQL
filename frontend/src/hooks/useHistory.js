import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import toast from 'react-hot-toast';
import { historyApi } from '../services/api';

export function useHistory(params = {}) {
  return useQuery({
    queryKey: ['history', params],
    queryFn: () => historyApi.list(params).then(r => r.data),
    staleTime: 10000,
  });
}

export function useSavedQueries() {
  return useQuery({
    queryKey: ['saved-queries'],
    queryFn: () => historyApi.saved().then(r => r.data),
    staleTime: 15000,
  });
}

export function useSaveQuery() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, name }) => historyApi.save(id, name),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['saved-queries'] });
      qc.invalidateQueries({ queryKey: ['history'] });
      toast.success('Query saved');
    },
    onError: () => toast.error('Failed to save query'),
  });
}

export function useClearHistory() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (type) => historyApi.clear(type),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['history'] });
      qc.invalidateQueries({ queryKey: ['history-all'] });
      qc.invalidateQueries({ queryKey: ['analytics-stats'] });
      qc.invalidateQueries({ queryKey: ['analytics-errors'] });
      qc.invalidateQueries({ queryKey: ['saved-queries'] });
      toast.success('Audit logs cleared successfully');
    },
    onError: () => toast.error('Failed to clear audit logs'),
  });
}
