import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
  headers: {
    'Content-Type': 'application/json',
  },
});

/**
 * Normalize Axios or backend JSON errors into a consistent UI-friendly object.
 */
export function normalizeApiError(error) {
  if (axios.isAxiosError(error)) {
    if (error.response) {
      const payload = error.response.data;
      const backendError = payload?.error;
      return {
        status: error.response.status,
        code: backendError?.code || 'http_error',
        message:
          backendError?.message ||
          `Backend returned HTTP ${error.response.status}.`,
        details: backendError?.details ?? null,
      };
    }

    if (error.request) {
      return {
        status: null,
        code: 'network_error',
        message: `Unable to reach backend server at ${API_BASE_URL}. Verify that FastAPI is running and CORS is configured.`,
        details: error.message,
      };
    }
  }

  return {
    status: null,
    code: 'unexpected_error',
    message: error?.message || 'An unexpected error occurred.',
    details: null,
  };
}

apiClient.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(normalizeApiError(error))
);

export { API_BASE_URL };
