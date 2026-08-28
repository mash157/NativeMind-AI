import { API_BASE_URL } from './api.js';

/**
 * Build standard headers including the bearer token.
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
 * Get comprehensive system status (Ollama, models, DB, config).
 */
export async function getSystemStatus() {
  const resp = await fetch(`${API_BASE_URL}/api/system/status`, {
    headers: authHeaders(),
  });
  if (!resp.ok) throw new Error('Failed to get system status');
  return resp.json();
}

/**
 * Get storage statistics (conversation count, message count, DB size).
 */
export async function getStorageStats() {
  const resp = await fetch(`${API_BASE_URL}/api/system/stats`, {
    headers: authHeaders(),
  });
  if (!resp.ok) throw new Error('Failed to get storage stats');
  return resp.json();
}

/**
 * Get backend health status (quick check).
 */
export async function getBackendHealth() {
  try {
    const resp = await fetch(`${API_BASE_URL}/api/health`, {
      headers: authHeaders(),
    });
    if (!resp.ok) return { status: 'error', ok: false };
    const data = await resp.json();
    return { status: 'ok', ok: true, data };
  } catch {
    return { status: 'unreachable', ok: false };
  }
}

/**
 * Force refresh all system status data.
 * Useful for the Settings refresh button.
 */
export async function refreshAllStatus() {
  const [status, stats, health] = await Promise.allSettled([
    getSystemStatus(),
    getStorageStats(),
    getBackendHealth(),
  ]);

  return {
    systemStatus: status.status === 'fulfilled' ? status.value : null,
    storageStats: stats.status === 'fulfilled' ? stats.value : null,
    backendHealth: health.status === 'fulfilled' ? health.value : { status: 'error', ok: false },
  };
}
