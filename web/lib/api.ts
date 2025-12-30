export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || '';

export function getToken(): string | null {
  if (typeof window === 'undefined') {
    return null;
  }
  return window.localStorage.getItem('mcp_token');
}

export function setToken(token: string) {
  if (typeof window === 'undefined') {
    return;
  }
  window.localStorage.setItem('mcp_token', token);
}

export async function apiFetch(path: string, options: RequestInit = {}) {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (!headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers
  });
  return response;
}
