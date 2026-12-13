import { apiGet } from './apiClient';
import type { HealthResponse } from '../types/api';

export async function fetchHealthStatus(
  signal?: AbortSignal
): Promise<{ data: HealthResponse; latencyMs: number }> {
  const startedAt = performance.now();
  const data = await apiGet<HealthResponse>('/health', signal);
  const latencyMs = Math.max(1, Math.round(performance.now() - startedAt));
  return { data, latencyMs };
}
