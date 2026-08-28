/**
 * Formatting utility functions
 */

export function formatTime(date) {
  const d = date || new Date();
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

export function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function generateTitle(text, maxWords = 6) {
  const words = text.split(/\s+/).slice(0, maxWords);
  return words.join(' ') + (text.split(/\s+/).length > maxWords ? '…' : '');
}

export function getConversationGroup(date) {
  const now = new Date();
  const d = new Date(date);
  const diffDays = Math.floor((now - d) / (1000 * 60 * 60 * 24));
  if (diffDays < 1) return 'Today';
  if (diffDays < 2) return 'Yesterday';
  if (diffDays < 8) return 'Previous 7 Days';
  return 'Older';
}
