"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import type { EvaluationRequest } from "@/lib/api/types";

export const queryKeys = {
  health: ["health"] as const,
  models: ["models"] as const,
  overview: ["overview"] as const,
  evaluations: ["evaluations"] as const,
  comparison: ["comparison"] as const,
  report: (id: string) => ["report", id] as const,
  batchReport: (id: string) => ["batch-report", id] as const,
};

export function useHealth() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: api.health,
    refetchInterval: 30_000,
  });
}

export function useModels() {
  return useQuery({ queryKey: queryKeys.models, queryFn: api.models });
}

export function useOverview() {
  return useQuery({ queryKey: queryKeys.overview, queryFn: api.overview });
}

export function useEvaluations() {
  return useQuery({
    queryKey: queryKeys.evaluations,
    queryFn: api.evaluations,
    refetchInterval: (query) => {
      const runs = query.state.data;
      const active = runs?.some(
        (run) => run.status === "queued" || run.status === "running",
      );
      return active ? 2_000 : false;
    },
  });
}

export function useComparison() {
  return useQuery({ queryKey: queryKeys.comparison, queryFn: api.comparison });
}

export function useReport(id: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.report(id),
    queryFn: () => api.report(id),
    enabled: enabled && Boolean(id),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "queued" || status === "running" ? 2_000 : false;
    },
  });
}

export function useBatchReport(id: string) {
  return useQuery({
    queryKey: queryKeys.batchReport(id),
    queryFn: () => api.batchReport(id),
    refetchInterval: (query) => {
      const status = query.state.data?.batch.status;
      return status === "queued" || status === "running" ? 2_000 : false;
    },
  });
}

export function useStartEvaluation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: EvaluationRequest) => api.startEvaluation(input),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.evaluations }),
        queryClient.invalidateQueries({ queryKey: queryKeys.overview }),
      ]);
    },
  });
}
