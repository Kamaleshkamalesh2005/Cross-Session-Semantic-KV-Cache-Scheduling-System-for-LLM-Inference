import { useCallback, useEffect, useState } from 'react';
import { fetchHealthStatus } from '../api/healthApi';

/**
 * Poll GET /api/health to track live backend + Ollama (llama3.2:1b) status.
 * Status values: 'loading' | 'connected' | 'disconnected'
 */
export function useModelStatus() {
  const [modelStatus, setModelStatus] = useState('loading');
  const [healthData, setHealthData] = useState(null);
  const [healthError, setHealthError] = useState(null);

  const refreshStatus = useCallback(async () => {
    try {
      const { data } = await fetchHealthStatus();
      setHealthData(data);
      setHealthError(null);
      const isConnected =
        data?.ollama?.status === 'reachable' &&
        data?.ollama?.model_available === true;
      setModelStatus(isConnected ? 'connected' : 'disconnected');
    } catch (err) {
      setHealthError(err);
      setModelStatus('disconnected');
    }
  }, []);

  useEffect(() => {
    refreshStatus();
    const intervalId = setInterval(refreshStatus, 15000);
    return () => clearInterval(intervalId);
  }, [refreshStatus]);

  return {
    modelStatus,
    healthData,
    healthError,
    refreshStatus,
  };
}
