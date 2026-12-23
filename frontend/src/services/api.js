/**
 * Centralized API Service for Nursing RAG Chatbot.
 * Communicates with the FastAPI backend on http://127.0.0.1:8000.
 * Supports session-based short-term conversation memory.
 * Ensures zero credential leakage and clean error translation for users.
 */

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

/**
 * Submit a nursing question to the RAG pipeline with optional session ID.
 * @param {string} question 
 * @param {string|null} sessionId
 * @returns {Promise<{
 *   success: boolean,
 *   session_id: string,
 *   question: string,
 *   answer: string,
 *   sources: string[],
 *   provider: string,
 *   model: string,
 *   telemetry?: object,
 *   error?: string
 * }>}
 */
export async function sendChatMessage(question, sessionId = null) {
  const clean = (question || '').trim();
  if (!clean) {
    throw new Error('Please enter a question before sending.');
  }

  if (clean.length > 500) {
    throw new Error('Your question exceeds the maximum limit of 500 characters.');
  }

  const payload = { question: clean };
  if (sessionId && typeof sessionId === 'string' && sessionId.trim()) {
    payload.session_id = sessionId.trim();
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 120000); // 120s timeout for local models

  try {
    const res = await fetch(`${API_BASE_URL}/api/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json'
      },
      body: JSON.stringify(payload),
      signal: controller.signal
    });

    clearTimeout(timeoutId);

    if (!res.ok) {
      let errorDetail = 'Server returned an unexpected error.';
      try {
        const errorData = await res.json();
        errorDetail = errorData.detail || errorDetail;
      } catch (e) {
        // Fallback to HTTP status text
        errorDetail = res.statusText || errorDetail;
      }

      if (res.status === 400 || res.status === 422) {
        throw new Error(`Validation Error: ${errorDetail}`);
      } else if (res.status === 503) {
        throw new Error(`Service Unavailable: ${errorDetail}`);
      } else {
        throw new Error(`Server Error (${res.status}): ${errorDetail}`);
      }
    }

    const data = await res.json();
    return data;
  } catch (err) {
    clearTimeout(timeoutId);

    if (err.name === 'AbortError') {
      throw new Error('Request timed out while waiting for AI generation. Please try again.');
    }

    if (err.message && (err.message.includes('Failed to fetch') || err.message.includes('NetworkError'))) {
      throw new Error(
        'Cannot connect to the FastAPI backend at http://127.0.0.1:8000. ' +
        'Please ensure the backend server is running.'
      );
    }

    throw err;
  }
}

/**
 * Clear session conversation history in the backend.
 * @param {string} sessionId 
 */
export async function clearSessionHistory(sessionId) {
  if (!sessionId) return { cleared: false };
  try {
    const res = await fetch(`${API_BASE_URL}/api/chat/history/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
      headers: { 'Accept': 'application/json' },
      signal: AbortSignal.timeout(3000)
    });
    if (!res.ok) return { cleared: false };
    return await res.json();
  } catch (err) {
    console.warn('Backend clearSessionHistory warning:', err.message);
    return { cleared: false };
  }
}

/**
 * Check backend readiness and uptime.
 */
export async function checkBackendHealth() {
  try {
    const res = await fetch(`${API_BASE_URL}/api/health`, {
      method: 'GET',
      headers: { 'Accept': 'application/json' },
      signal: AbortSignal.timeout(3000)
    });
    if (!res.ok) return { healthy: false, error: `HTTP ${res.status}` };
    const data = await res.json();
    return { healthy: data.status === 'healthy', data };
  } catch (err) {
    return { healthy: false, error: err.message };
  }
}

/**
 * Check live PostgreSQL + pgvector status.
 */
export async function checkDatabaseHealth() {
  try {
    const res = await fetch(`${API_BASE_URL}/api/database/health`, {
      method: 'GET',
      headers: { 'Accept': 'application/json' },
      signal: AbortSignal.timeout(4000)
    });
    if (!res.ok) return { healthy: false, error: `HTTP ${res.status}` };
    const data = await res.json();
    return { healthy: data.status === 'healthy', data };
  } catch (err) {
    return { healthy: false, error: err.message };
  }
}

/**
 * Retrieve system metadata (active provider, model, total chunks).
 */
export async function getSystemInfo() {
  try {
    const res = await fetch(`${API_BASE_URL}/api/info`, {
      method: 'GET',
      headers: { 'Accept': 'application/json' },
      signal: AbortSignal.timeout(3000)
    });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    return null;
  }
}
