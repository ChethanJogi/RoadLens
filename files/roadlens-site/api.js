/* RoadLens API client.
   Used only when the site is served by the FastAPI backend (window.ROADLENS_API_MODE).
   In the static download the site runs in offline demo mode and this client is idle. */
(function () {
  'use strict';
  const base = window.ROADLENS_API_BASE || '';
  let csrf = null;
  const pending = new Map();

  async function request(method, path, body, pdf = false) {
    const headers = { 'Accept': pdf ? 'application/pdf' : 'application/json' };
    const multipart = body instanceof FormData;
    if (body !== undefined && !multipart) headers['Content-Type'] = 'application/json';
    if (csrf && method !== 'GET') headers['X-CSRF-Token'] = csrf;
    const res = await fetch(base + path, {
      method,
      headers,
      credentials: 'same-origin',
      signal: AbortSignal.timeout(30000),
      body: body === undefined || multipart ? body : JSON.stringify(body)
    });
    if (pdf && res.ok && res.headers.get('content-type')?.startsWith('application/pdf')) return res.blob();
    let data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (!res.ok) {
      const detail = data && (data.error || (typeof data.detail === 'string' ? data.detail : (data.detail && data.detail.message)));
      const err = new Error(detail || ('Request failed (' + res.status + ')'));
      err.status = res.status;
      err.data = data;
      err.retryAfter = res.headers.get('Retry-After');
      throw err;
    }
    if (data === null) throw new Error('The server returned an unreadable response.');
    return data;
  }

  async function checkedProduct(method, path, body) {
    const data = await request(method, path, body);
    const snapshot = window.DASH_DATA;
    if (data.data_version !== snapshot.meta.dataVersion || data.model_version !== snapshot.model.version ||
        data.preferred_forecast !== snapshot.model.preferred.id) {
      const error = new Error('Server and bundled data or model versions differ. Reload after rebuilding the site snapshot.');
      error.code = 'release-mismatch';
      throw error;
    }
    return data;
  }

  function product(method, path, body) {
    if (path !== '/api/predict' && path !== '/api/explain') return checkedProduct(method, path, body);
    const key = path + JSON.stringify(body);
    if (!pending.has(key)) {
      pending.set(key, checkedProduct(method, path, body).finally(() => pending.delete(key)));
    }
    return pending.get(key);
  }

  window.RoadLensAPI = {
    enabled: !!window.ROADLENS_API_MODE,
    setCsrf(t) { csrf = t || null; },
    login: async (email, password) => { const d = await request('POST', '/api/auth/login', { email, password }); csrf = d.csrf_token; return d; },
    logout: async () => { await request('POST', '/api/auth/logout'); csrf = null; },
    me: async () => { const d = await request('GET', '/api/auth/me'); csrf = d.csrf_token; return d; },
    get: path => request('GET', path),
    product,
    assistantPdf: body => request('POST', '/api/assistant/report', {...body, format:'pdf'}, true),
    pdf: body => request('POST', '/api/reports/generate', { ...body, format: 'pdf' }, true),
    post: (path, body) => request('POST', path, body),
    put: (path, body) => request('PUT', path, body),
    patch: (path, body) => request('PATCH', path, body),
    del: path => request('DELETE', path)
  };
})();
