import { API_BASE_URL } from './api.js';

/**
 * Build standard headers including the bearer token when available.
 */
function authHeaders(extra = {}) {
  const headers = { ...extra };
  try {
    const token = localStorage.getItem('nm-auth-token');
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
  } catch { /* ignore */ }
  return headers;
}

/**
 * Handle common non-ok responses.
 */
function handleAuthError(resp) {
  if (resp.status === 401) {
    try { localStorage.removeItem('nm-auth-token'); } catch { /* ignore */ }
    if (!window.location.pathname.startsWith('/login')) {
      window.location.href = '/login';
    }
  }
}

/**
 * List all conversations for the current user.
 */
export async function listConversations() {
  const resp = await fetch(`${API_BASE_URL}/api/conversations`, {
    headers: authHeaders(),
  });
  if (!resp.ok) {
    handleAuthError(resp);
    throw new Error(`Failed to list conversations: ${resp.status}`);
  }
  return resp.json();
}

/**
 * Get a single conversation with all messages.
 */
export async function getConversation(conversationId) {
  const resp = await fetch(`${API_BASE_URL}/api/conversations/${conversationId}`, {
    headers: authHeaders(),
  });
  if (!resp.ok) {
    handleAuthError(resp);
    if (resp.status === 404) throw new Error('Conversation not found');
    throw new Error(`Failed to get conversation: ${resp.status}`);
  }
  return resp.json();
}

/**
 * Create a new conversation.
 */
export async function createConversation(title = 'New Chat') {
  const resp = await fetch(`${API_BASE_URL}/api/conversations`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ title }),
  });
  if (!resp.ok) {
    handleAuthError(resp);
    throw new Error(`Failed to create conversation: ${resp.status}`);
  }
  return resp.json();
}

/**
 * Update a conversation's title.
 */
export async function updateConversation(conversationId, title) {
  const resp = await fetch(`${API_BASE_URL}/api/conversations/${conversationId}`, {
    method: 'PATCH',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ title }),
  });
  if (!resp.ok) {
    handleAuthError(resp);
    throw new Error(`Failed to update conversation: ${resp.status}`);
  }
  return resp.json();
}

/**
 * Delete a conversation.
 */
export async function deleteConversation(conversationId) {
  const resp = await fetch(`${API_BASE_URL}/api/conversations/${conversationId}`, {
    method: 'DELETE',
    headers: authHeaders(),
  });
  if (!resp.ok) {
    handleAuthError(resp);
    throw new Error(`Failed to delete conversation: ${resp.status}`);
  }
  return true;
}

/**
 * Search conversations by query string.
 */
export async function searchConversations(query) {
  const params = new URLSearchParams();
  if (query) params.set('q', query);
  const resp = await fetch(`${API_BASE_URL}/api/conversations/search?${params}`, {
    headers: authHeaders(),
  });
  if (!resp.ok) {
    handleAuthError(resp);
    throw new Error(`Failed to search conversations: ${resp.status}`);
  }
  return resp.json();
}
