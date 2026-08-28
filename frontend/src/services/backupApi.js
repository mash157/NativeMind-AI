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
 * Download a blob as a file.
 */
function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

/**
 * Export a single conversation as JSON.
 */
export async function exportConversationJSON(conversationId) {
  const resp = await fetch(
    `${API_BASE_URL}/api/conversations/${conversationId}/export`,
    { headers: authHeaders() }
  );
  if (!resp.ok) throw new Error(`Export failed: ${resp.status}`);
  const blob = await resp.blob();
  const disposition = resp.headers.get('content-disposition') || '';
  const filenameMatch = disposition.match(/filename="?(.+?)"?$/);
  const filename = filenameMatch ? filenameMatch[1] : 'nativemind-conversation.json';
  downloadBlob(blob, filename);
  return filename;
}

/**
 * Export a single conversation as Markdown.
 */
export async function exportConversationMarkdown(conversationId) {
  const resp = await fetch(
    `${API_BASE_URL}/api/conversations/${conversationId}/export/markdown`,
    { headers: authHeaders() }
  );
  if (!resp.ok) throw new Error(`Export failed: ${resp.status}`);
  const blob = await resp.blob();
  const disposition = resp.headers.get('content-disposition') || '';
  const filenameMatch = disposition.match(/filename="?(.+?)"?$/);
  const filename = filenameMatch ? filenameMatch[1] : 'nativemind-conversation.md';
  downloadBlob(blob, filename);
  return filename;
}

/**
 * Export a single conversation as plain text.
 */
export async function exportConversationText(conversationId) {
  const resp = await fetch(
    `${API_BASE_URL}/api/conversations/${conversationId}/export/text`,
    { headers: authHeaders() }
  );
  if (!resp.ok) throw new Error(`Export failed: ${resp.status}`);
  const blob = await resp.blob();
  const disposition = resp.headers.get('content-disposition') || '';
  const filenameMatch = disposition.match(/filename="?(.+?)"?$/);
  const filename = filenameMatch ? filenameMatch[1] : 'nativemind-conversation.txt';
  downloadBlob(blob, filename);
  return filename;
}

/**
 * Export a single conversation as PDF.
 */
export async function exportConversationPDF(conversationId) {
  const resp = await fetch(
    `${API_BASE_URL}/api/conversations/${conversationId}/export/pdf`,
    { headers: authHeaders() }
  );
  if (!resp.ok) throw new Error(`PDF export failed: ${resp.status}`);
  const blob = await resp.blob();
  const disposition = resp.headers.get('content-disposition') || '';
  const filenameMatch = disposition.match(/filename="?(.+?)"?$/);
  const filename = filenameMatch ? filenameMatch[1] : 'nativemind-conversation.pdf';
  downloadBlob(blob, filename);
  return filename;
}

/**
 * Export a single conversation as Word document (.docx).
 */
export async function exportConversationDOCX(conversationId) {
  const resp = await fetch(
    `${API_BASE_URL}/api/conversations/${conversationId}/export/docx`,
    { headers: authHeaders() }
  );
  if (!resp.ok) throw new Error(`Word export failed: ${resp.status}`);
  const blob = await resp.blob();
  const disposition = resp.headers.get('content-disposition') || '';
  const filenameMatch = disposition.match(/filename="?(.+?)"?$/);
  const filename = filenameMatch ? filenameMatch[1] : 'nativemind-conversation.docx';
  downloadBlob(blob, filename);
  return filename;
}

/**
 * Export all conversations as JSON.
 */
export async function exportAllConversations() {
  const resp = await fetch(
    `${API_BASE_URL}/api/conversations/export`,
    { headers: authHeaders() }
  );
  if (!resp.ok) throw new Error(`Export failed: ${resp.status}`);
  const blob = await resp.blob();
  downloadBlob(blob, 'nativemind-backup-all.json');
  return 'nativemind-backup-all.json';
}

/**
 * Import conversations from a JSON backup file.
 */
export async function importConversations(file) {
  const formData = new FormData();
  formData.append('file', file);

  const resp = await fetch(`${API_BASE_URL}/api/conversations/import`, {
    method: 'POST',
    headers: authHeaders(),
    body: formData,
  });

  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    throw new Error(err.detail || `Import failed: ${resp.status}`);
  }

  return resp.json();
}
