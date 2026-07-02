const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000/api";

let authHandlers = {
  getToken: () => null,
  setSession: () => {},
  clearSession: () => {},
};

export function configureAuthHandlers(handlers) {
  authHandlers = { ...authHandlers, ...handlers };
}

async function request(path, options = {}) {
  const { token, headers, retryAuth = true, ...rest } = options;
  const activeToken = token ?? authHandlers.getToken?.();
  const response = await fetch(`${API_BASE}${path}`, {
    ...rest,
    credentials: "include",
    headers: {
      ...(rest.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(activeToken ? { Authorization: `Bearer ${activeToken}` } : {}),
      ...(headers || {}),
    },
  });
  const text = await response.text();
  const payload = text ? JSON.parse(text) : null;
  if (response.status === 401 && retryAuth && path !== "/auth/refresh") {
    try {
      const refreshed = await request("/auth/refresh", { method: "POST", retryAuth: false });
      authHandlers.setSession?.(refreshed);
      return request(path, { ...options, token: refreshed.access_token, retryAuth: false });
    } catch (error) {
      authHandlers.clearSession?.();
    }
  }
  if (!response.ok) {
    if (response.status === 401) authHandlers.clearSession?.();
    throw new Error(payload?.error?.message || payload?.detail || "Request failed");
  }
  return payload?.data ?? payload;
}

export const api = {
  signup: (body) => request("/auth/signup", { method: "POST", body: JSON.stringify(body), retryAuth: false }),
  login: (body) => request("/auth/login", { method: "POST", body: JSON.stringify(body), retryAuth: false }),
  refresh: () => request("/auth/refresh", { method: "POST", retryAuth: false }),
  me: (token) => request("/auth/me", { token }),
  logout: () => request("/auth/logout", { method: "POST", retryAuth: false }),
  sourceTypes: (token) => request("/sources/types", { token }),
  ingestUrl: (token, body) => request("/sources/url", { token, method: "POST", body: JSON.stringify(body) }),
  ingestFile: (token, file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/sources/file", { token, method: "POST", body: form });
  },
  documents: (token, params = {}) => request(withQuery("/documents", params), { token }),
  deleteDocument: (token, id) => request(`/documents/${id}`, { token, method: "DELETE" }),
  jobs: (token, params = {}) => request(withQuery("/jobs", params), { token }),
  retryJob: (token, id) => request(`/jobs/${id}/retry`, { token, method: "POST" }),
  cancelJob: (token, id) => request(`/jobs/${id}`, { token, method: "DELETE" }),
  clearCompleted: (token) => request("/jobs/completed", { token, method: "DELETE" }),
  chatSessions: (token, params = {}) => request(withQuery("/chat/sessions", params), { token }),
  chatMessages: (token, id, params = {}) => request(withQuery(`/chat/sessions/${id}/messages`, params), { token }),
  deleteChat: (token, id) => request(`/chat/sessions/${id}`, { token, method: "DELETE" }),
  ask: (token, body) => request("/chat", { token, method: "POST", body: JSON.stringify(body) }),
};

function withQuery(path, params) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null) query.set(key, String(value));
  });
  const text = query.toString();
  return text ? `${path}?${text}` : path;
}
