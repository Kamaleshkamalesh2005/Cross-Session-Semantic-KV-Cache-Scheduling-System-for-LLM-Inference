import { apiClient } from './client';

export async function embedPrompt({ prompt, sessionId = null, similarityThreshold = null }) {
  const payload = { prompt };
  if (sessionId) payload.session_id = sessionId;
  if (similarityThreshold !== null) payload.similarity_threshold = similarityThreshold;
  const response = await apiClient.post('/api/semantic/embed', payload);
  return response.data;
}

export async function searchSemanticMatches({
  prompt,
  sessionId = null,
  topK = 5,
  similarityThreshold = null,
}) {
  const payload = { prompt, top_k: topK };
  if (sessionId) payload.session_id = sessionId;
  if (similarityThreshold !== null) payload.similarity_threshold = similarityThreshold;
  const response = await apiClient.post('/api/semantic/search', payload);
  return response.data;
}

export async function fetchSemanticClusters(similarityThreshold = null) {
  const params = {};
  if (similarityThreshold !== null) params.similarity_threshold = similarityThreshold;
  const response = await apiClient.get('/api/semantic/clusters', { params });
  return response.data;
}

export async function fetchSemanticHistory(sessionId = null, limit = 50) {
  const params = { limit };
  if (sessionId) params.session_id = sessionId;
  const response = await apiClient.get('/api/semantic/history', { params });
  return response.data;
}

export async function fetchSemanticConfig() {
  const response = await apiClient.get('/api/semantic/config');
  return response.data;
}

export async function updateSemanticThreshold(similarityThreshold) {
  const response = await apiClient.put('/api/semantic/config', {
    similarity_threshold: similarityThreshold,
  });
  return response.data;
}
