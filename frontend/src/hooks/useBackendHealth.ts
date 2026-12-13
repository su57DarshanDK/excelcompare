import { useCallback, useEffect, useState } from 'react';
import { fetchHealthStatus } from '../services/healthService';
import type { HealthResponse } from '../types/api';

export interface BackendHealthState {
  status: 'loading' | 'connected' | 'error';
  health: HealthResponse | null;
  latencyMs: number | null;
  errorMessage: string | null;
  lastCheckedAt: string | null;
}

export function useBackendHealth() {
  const [state, setState] = useState<BackendHealthState>({
    status: 'loading',
    health: null,
    latencyMs: null,
    errorMessage: null,
    lastCheckedAt: null,
  });

  const checkHealth = useCallback(async (signal?: AbortSignal) => {
    setState((prev) => ({
      ...prev,
      status: 'loading',
      errorMessage: null,
    }));

    try {
      const { data, latencyMs } = await fetchHealthStatus(signal);
      setState({
        status: 'connected',
        health: data,
        latencyMs,
        errorMessage: null,
        lastCheckedAt: new Date().toISOString(),
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        return;
      }
      setState({
        status: 'error',
        health: null,
        latencyMs: null,
        errorMessage:
          error instanceof Error
            ? error.message
            : 'Unable to connect to backend API.',
        lastCheckedAt: new Date().toISOString(),
      });
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void checkHealth(controller.signal);
    return () => controller.abort();
  }, [checkHealth]);

  return {
    ...state,
    refresh: () => checkHealth(),
  };
}
