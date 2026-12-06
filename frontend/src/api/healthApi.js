import { apiClient } from './client';

/**
 * Query GET /api/health and measure client-side HTTP round-trip duration.
 */
export async function fetchHealthStatus() {
  const startedAt = performance.now();
  const response = await apiClient.get('/api/health');
  const roundTripMs = Number((performance.now() - startedAt).toFixed(2));

  return {
    data: response.data,
    roundTripMs,
  };
}
