const API_BASE = import.meta.env.VITE_API_BASE || "/api";

function token() {
  return localStorage.getItem("accessToken") || "";
}

async function request(path, options = {}) {
  const headers = {
    ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(options.headers || {}),
  };
  const t = token();
  if (t) headers.Authorization = `Bearer ${t}`;
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 401) {
    localStorage.removeItem("accessToken");
    if (!path.includes("/auth/login")) {
      window.location.href = "/login";
    }
  }
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return res.text();
}

export const api = {
  login: (username, password) =>
    request("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  me: () => request("/auth/me"),
  health: () => request("/health"),
  stats: () => request("/dashboard/stats"),
  agents: () => request("/agents"),
  startAgent: (agentId) =>
    request(`/agents/${agentId}/start`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  executions: () => request("/executions"),
  execution: (id) => request(`/executions/${id}`),
  logs: (id) => request(`/executions/${id}/logs`),
  cancel: (id) => request(`/executions/${id}/cancel`, { method: "POST" }),
  jobs: (params = {}) => {
    const q = new URLSearchParams(params).toString();
    return request(`/jobs${q ? `?${q}` : ""}`);
  },
  job: (id) => request(`/jobs/${encodeURIComponent(id)}`),
  prepareApply: (id) =>
    request(`/jobs/${encodeURIComponent(id)}/apply`, {
      method: "POST",
      body: JSON.stringify({ approve: true }),
    }),
  updateJobStatus: (id, status, notes = "") =>
    request(`/jobs/${encodeURIComponent(id)}/status`, {
      method: "POST",
      body: JSON.stringify({ status, notes }),
    }),
  profiles: () => request("/profiles"),
  createProfile: (body) =>
    request("/profiles", { method: "POST", body: JSON.stringify(body) }),
  updateProfile: (folder, body) =>
    request(`/profiles/${encodeURIComponent(folder)}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  deleteProfile: (folder) =>
    request(`/profiles/${encodeURIComponent(folder)}?confirm=true`, { method: "DELETE" }),
  files: (path = "output") => request(`/files?path=${encodeURIComponent(path)}`),
  downloadUrl: (path) => `${API_BASE}/files/download?path=${encodeURIComponent(path)}`,
  scheduler: () => request("/scheduler"),
  setScheduler: (enabled) =>
    request("/scheduler", { method: "PUT", body: JSON.stringify({ enabled }) }),
};
