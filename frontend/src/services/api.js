export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

/**
 * Read the stored auth token from localStorage.
 * This is a thin helper so API functions don't depend on React context.
 */
function getToken() {
  try {
    return localStorage.getItem('nm-auth-token');
  } catch {
    return null;
  }
}

/**
 * Build standard headers including the bearer token when available.
 */
function authHeaders(extra = {}) {
  const headers = { ...extra };
  const token = getToken();
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

/**
 * Handle common non-ok responses (e.g. 401 → clear token & redirect).
 */
function handleAuthError(resp) {
  if (resp.status === 401) {
    try { localStorage.removeItem('nm-auth-token'); } catch { /* ignore */ }
    // Redirect to login if not already there
    if (!window.location.pathname.startsWith('/login')) {
      window.location.href = '/login';
    }
  }
}

export async function getHealth() {
  const resp = await fetch(`${API_BASE_URL}/api/health`, {
    headers: authHeaders(),
  });
  if (!resp.ok) {
    handleAuthError(resp);
    throw new Error('Health check failed');
  }
  return resp.json();
}

export async function getModels() {
  const resp = await fetch(`${API_BASE_URL}/api/models`, {
    headers: authHeaders(),
  });
  if (!resp.ok) {
    handleAuthError(resp);
    throw new Error('Failed to fetch models');
  }
  return resp.json();
}

/**
 * Upload a file (image or PDF) and return the upload info.
 */
export async function uploadFile(file) {
  const formData = new FormData();
  formData.append('file', file);
  const resp = await fetch(`${API_BASE_URL}/api/documents/upload`, {
    method: 'POST',
    headers: authHeaders(), // Don't set Content-Type — browser sets multipart boundary
    body: formData,
  });
  if (!resp.ok) {
    handleAuthError(resp);
    const err = await resp.json().catch(() => ({}));
    throw new Error(err.detail || `Upload failed: ${resp.status}`);
  }
  return resp.json();
}

/**
 * Send a chat message and return an async generator that yields content chunks.
 * Uses Server-Sent Events from the FastAPI backend.
 *
 * @param {Object} options
 * @param {string} options.model - Model ID: 'auto', 'qwen3:8b', or 'qwen3-vl:4b'
 * @param {Array} options.messages - Conversation history [{role, content}]
 * @param {string} options.conversationId - Optional conversation ID
 * @param {Array} options.attachments - Optional attachments [{filename, content_type, image_base64}]
 */
export async function* streamChat({ model, messages, conversationId, attachments }) {
  const resp = await fetch(`${API_BASE_URL}/api/chat`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({
      model: model || 'auto',
      messages,
      conversation_id: conversationId || null,
      attachments: attachments || [],
    }),
  });

  if (!resp.ok) {
    handleAuthError(resp);
    const err = await resp.text();
    throw new Error(err || `Chat request failed: ${resp.status}`);
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop(); // keep incomplete line in buffer

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      const jsonStr = line.slice(6);
      if (!jsonStr.trim()) continue;

      try {
        const data = JSON.parse(jsonStr);
        if (data.error) {
          throw new Error(data.error);
        }
        yield data;
      } catch (e) {
        if (e.message && !e.message.includes('JSON')) {
          throw e;
        }
      }
    }
  }
}
