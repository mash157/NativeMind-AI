/**
 * Application-wide constants
 */

export const APP_NAME = 'NativeMind';
export const APP_VERSION = '1.0.0';

export const STORAGE_KEYS = {
  THEME: 'nm-theme',
  CONVERSATIONS: 'nm-conversations',
  SETTINGS: 'nm-settings',
  MESSAGES_PREFIX: 'nm-messages-',
};

export const API_ENDPOINTS = {
  HEALTH: '/api/health',
  CHAT: '/api/chat',
  MODELS: '/api/models',
  AUTH_LOGIN: '/api/auth/login',
  AUTH_SIGNUP: '/api/auth/signup',
  UPLOAD: '/api/upload',
};

export const DEFAULT_SETTINGS = {
  language: 'English',
  notifications: true,
  defaultModel: 'Qwen 3',
  temperature: 0.7,
  streaming: true,
  localProcessing: false,
  fontSize: 'Medium',
  saveConversations: true,
  analytics: false,
};
