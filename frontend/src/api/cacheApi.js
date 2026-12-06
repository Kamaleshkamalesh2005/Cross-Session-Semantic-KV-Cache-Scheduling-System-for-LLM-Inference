import { apiClient } from './client';

export async function fetchCacheOverview() {
  const response = await apiClient.get('/api/cache/overview');
  return response.data;
}

export async function fetchCacheEntries({ tier = null, sessionId = null, includeEvicted = false } = {}) {
  const params = { include_evicted: includeEvicted };
  if (tier) params.tier = tier;
  if (sessionId) params.session_id = sessionId;
  const response = await apiClient.get('/api/cache/entries', { params });
  return response.data;
}

export async function fetchSchedulerConfig() {
  const response = await apiClient.get('/api/cache/scheduler');
  return response.data;
}

export async function updateSchedulerConfig({ algorithm, weights = null, rebalanceNow = true }) {
  const payload = { algorithm, rebalance_now: rebalanceNow };
  if (weights) payload.weights = weights;
  const response = await apiClient.put('/api/cache/scheduler', payload);
  return response.data;
}

export async function evictCacheEntries({ cacheId = null, tier = null, count = 1 } = {}) {
  const payload = { count };
  if (cacheId) payload.cache_id = cacheId;
  if (tier) payload.tier = tier;
  const response = await apiClient.post('/api/cache/evict', payload);
  return response.data;
}

export async function migrateCacheEntry({ cacheId = null, targetTier = null, rebalanceAll = false } = {}) {
  const payload = { rebalance_all: rebalanceAll };
  if (cacheId) payload.cache_id = cacheId;
  if (targetTier) payload.target_tier = targetTier;
  const response = await apiClient.post('/api/cache/migrate', payload);
  return response.data;
}

export async function runCompatibilityCheck({
  cacheId,
  incomingPrompt,
  modelId = null,
  modelRevision = null,
  tokenizerId = null,
  positionOffset = 0,
  numLayers = null,
}) {
  const payload = {
    cache_id: cacheId,
    incoming_prompt: incomingPrompt,
    position_offset: positionOffset,
  };
  if (modelId) payload.model_id = modelId;
  if (modelRevision) payload.model_revision = modelRevision;
  if (tokenizerId) payload.tokenizer_id = tokenizerId;
  if (numLayers) payload.num_layers = numLayers;
  const response = await apiClient.post('/api/cache/compatibility-check', payload);
  return response.data;
}
