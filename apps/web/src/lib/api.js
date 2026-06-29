const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000/api";

async function request(path, options = {}) {
  const { token, headers, ...rest } = options;
  const response = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: {
      ...(rest.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(headers || {}),
    },
  });
  const text = await response.text();
  const payload = text ? JSON.parse(text) : null;
  if (!response.ok) {
    throw new Error(payload?.error?.message || payload?.detail || "Request failed");
  }
  return payload?.data ?? payload;
}

export const api = {
  signup: (body) => request("/auth/signup", { method: "POST", body: JSON.stringify(body) }),
  login: (body) => request("/auth/login", { method: "POST", body: JSON.stringify(body) }),
  sourceTypes: (token) => request("/sources/types", { token }),
  ingestUrl: (token, body) => request("/sources/url", { token, method: "POST", body: JSON.stringify(body) }),
  ingestFile: (token, file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/sources/file", { token, method: "POST", body: form });
  },
  documents: (token) => request("/documents", { token }),
  deleteDocument: (token, id) => request(`/documents/${id}`, { token, method: "DELETE" }),
  jobs: (token) => request("/jobs", { token }),
  retryJob: (token, id) => request(`/jobs/${id}/retry`, { token, method: "POST" }),
  cancelJob: (token, id) => request(`/jobs/${id}`, { token, method: "DELETE" }),
  clearCompleted: (token) => request("/jobs/completed", { token, method: "DELETE" }),
  chatSessions: (token) => request("/chat/sessions", { token }),
  chatMessages: (token, id) => request(`/chat/sessions/${id}/messages`, { token }),
  deleteChat: (token, id) => request(`/chat/sessions/${id}`, { token, method: "DELETE" }),
  ask: (token, body) => request("/chat", { token, method: "POST", body: JSON.stringify(body) }),
};

