import { apiClient, API_BASE_URL } from './client';

export async function runBenchmark(config) {
  const response = await apiClient.post('/api/benchmarks/run', config);
  return response.data;
}

export async function fetchBenchmarkResults({ scenario = null, experimentGroupId = null } = {}) {
  const params = {};
  if (scenario) params.scenario = scenario;
  if (experimentGroupId) params.experiment_group_id = experimentGroupId;
  const response = await apiClient.get('/api/benchmarks/results', { params });
  return response.data;
}

export async function clearBenchmarkResults() {
  const response = await apiClient.delete('/api/benchmarks/results');
  return response.data;
}

export function getBenchmarkCsvExportUrl() {
  return `${API_BASE_URL}/api/benchmarks/export`;
}
