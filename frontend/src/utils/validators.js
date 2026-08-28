/**
 * Validation utility functions
 */

export function isValidEmail(email) {
  const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  return re.test(email);
}

export function isValidPassword(password) {
  return password && password.length >= 8;
}

export function isEmptyString(value) {
  return typeof value === 'string' && value.trim().length === 0;
}
