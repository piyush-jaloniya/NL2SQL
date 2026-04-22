// useConnections.js
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import toast from 'react-hot-toast';
import { connectionsApi } from '../services/api';

export function useConnections() {
  const qc = useQueryClient();

  const { data: connections = [], isLoading } = useQuery({
    queryKey: ['connections'],
    queryFn: () => connectionsApi.list().then(r => r.data),
    staleTime: 30000,
  });

  const createMutation = useMutation({
    mutationFn: (data) => connectionsApi.create(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['connections'] });
      toast.success('Connection created');
    },
    onError: (err) => toast.error(err.response?.data?.detail || 'Failed to create connection'),
  });

  const testMutation = useMutation({
    mutationFn: (id) => connectionsApi.test(id),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['connections'] });
      if (res.data.ok) toast.success(`Connected — ${res.data.table_count} tables found`);
      else toast.error(`Connection failed: ${res.data.error}`);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id) => connectionsApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['connections'] });
      toast.success('Connection removed');
    },
  });

  return {
    connections, isLoading,
    create: createMutation.mutate,
    test: testMutation.mutate,
    remove: deleteMutation.mutate,
    isCreating: createMutation.isPending,
    isTesting: testMutation.isPending,
  };
}

export function useSchema(connectionId) {
  return useQuery({
    queryKey: ['schema', connectionId],
    queryFn: () => connectionsApi.getSchema(connectionId).then(r => r.data),
    enabled: !!connectionId,
    staleTime: 300000,
  });
}
