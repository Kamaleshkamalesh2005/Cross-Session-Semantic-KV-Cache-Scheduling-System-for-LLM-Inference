import { apiClient } from './client';

export async function fetchSessions() {
  const response = await apiClient.get('/api/chat/sessions');
  return response.data;
}

export async function createSession(payload = {}) {
  const response = await apiClient.post('/api/chat/sessions', payload);
  return response.data;
}

export async function renameSession(sessionId, name) {
  const response = await apiClient.patch(`/api/chat/sessions/${sessionId}`, {
    name,
  });
  return response.data;
}

export async function deleteSession(sessionId) {
  await apiClient.delete(`/api/chat/sessions/${sessionId}`);
}

export async function fetchSessionHistory(sessionId) {
  const response = await apiClient.get(`/api/chat/history/${sessionId}`);
  return response.data;
}

export async function clearSessionHistory(sessionId) {
  const response = await apiClient.delete(`/api/chat/history/${sessionId}`);
  return response.data;
}

export async function sendChatMessage(sessionId, prompt) {
  const response = await apiClient.post('/api/chat', {
    session_id: sessionId,
    prompt,
  });
  return response.data;
}

export async function fetchInferenceMetrics() {
  const response = await apiClient.get('/api/chat/metrics');
  return response.data;
}
