// Centralized API handler with auto token refresh
const API = (() => {
  let accessToken = null; // stored in memory

  function setAccessToken(token) {
    accessToken = token;
    if (token) {
      localStorage.setItem('access_token', token);
    } else {
      localStorage.removeItem('access_token');
    }
  }

  function getAccessToken() {
    if (!accessToken) {
      accessToken = localStorage.getItem('access_token');
    }
    return accessToken;
  }

  async function request(path, options = {}, retry = true) {
    const headers = options.headers || {};
    const token = getAccessToken();
    if (token) headers['Authorization'] = `Bearer ${token}`;
    // Only set JSON Content-Type if body isn't FormData/Blob/ArrayBuffer
    const body = options.body;
    const isMultipart = (typeof FormData !== 'undefined' && body instanceof FormData) ||
                        (typeof Blob !== 'undefined' && body instanceof Blob) ||
                        (typeof ArrayBuffer !== 'undefined' && body instanceof ArrayBuffer);
    if (!headers['Content-Type'] && !isMultipart) {
      headers['Content-Type'] = 'application/json';
    }
    // CSRF: echo cookie value into header for non-GET API calls
    try {
      if ((options.method || 'GET').toUpperCase() !== 'GET' && path.startsWith('/api/')) {
        const csrf = document.cookie.split('; ').find(x => x.startsWith('csrf_token='));
        if (csrf) headers['X-CSRF-Token'] = decodeURIComponent(csrf.split('=')[1]);
      }
    } catch {}

    const resp = await fetch(path, {
      credentials: 'include', // include HttpOnly refresh cookie
      ...options,
      headers,
    });

    if (resp.status === 401 && retry) {
      const refreshed = await refreshAccessToken();
      if (refreshed) {
        return request(path, options, false);
      } else {
        Auth.logout();
        throw new Error('Unauthorized');
      }
    }

    return resp;
  }

  async function refreshAccessToken() {
    try {
      const headers = {};
      try {
        const csrf = document.cookie.split('; ').find(x => x.startsWith('csrf_token='));
        if (csrf) headers['X-CSRF-Token'] = decodeURIComponent(csrf.split('=')[1]);
      } catch {}
      const resp = await fetch('/api/v1/auth/refresh', {
        method: 'POST',
        credentials: 'include',
        headers,
      });
      if (!resp.ok) return false;
      const data = await resp.json();
      if (data.access_token) {
        setAccessToken(data.access_token);
        return true;
      }
    } catch (e) {
      console.error('Refresh failed', e);
    }
    return false;
  }

  return { request, setAccessToken, getAccessToken };
})();
