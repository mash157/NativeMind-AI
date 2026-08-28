import { API_BASE_URL } from './api.js';

async function request(path, payload) {
  let resp;
  try {
    resp = await fetch(`${API_BASE_URL}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  } catch {
    throw new Error('Could not connect to the authentication service. Please check that the server is running.');
  }
  let data;
  try {
    data = await resp.json();
  } catch {
    throw new Error('Authentication service endpoint not found. Please verify the server is running on the correct port.');
  }
  if (!resp.ok) {
    if (resp.status === 401) throw new Error('Invalid email or password.');
    if (resp.status === 409) throw new Error('An account with this email already exists.');
    if (resp.status === 404) throw new Error('Authentication service endpoint not found. Please verify the server is running.');
    if (resp.status === 422) throw new Error('Please check the information you entered.');
    if (resp.status >= 500) throw new Error('Server error. Please try again.');
    throw new Error(data.detail || 'Request failed. Please try again.');
  }
  return data;
}

export const authApi = {
  login: (email, password) => request('/api/auth/login', { email, password }),
  signup: (name, email, password) => request('/api/auth/signup', { name, email, password }),
  logout: (token) =>
    fetch(`${API_BASE_URL}/api/auth/logout`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    }),
  me: (token) =>
    fetch(`${API_BASE_URL}/api/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    }).then((r) => {
      if (!r.ok) throw new Error('Not authenticated');
      return r.json();
    }),
};
