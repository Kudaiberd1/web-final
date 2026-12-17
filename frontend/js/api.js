import { getToken, clearSession } from "./session.js";

export class ApiError extends Error {
  constructor(message, status, fieldErrors = {}) {
    super(message);
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

function parseError(status, body) {
  const detail = body && body.detail;
  if (typeof detail === "string") return new ApiError(detail, status);
  if (Array.isArray(detail)) {
    const fieldErrors = {};
    for (const e of detail) {
      const field = e.loc && e.loc[e.loc.length - 1];
      if (field && !fieldErrors[field]) fieldErrors[field] = e.msg.replace(/^Value error, /, "");
    }
    return new ApiError("Please fix the highlighted fields.", status, fieldErrors);
  }
  if (status >= 500) return new ApiError("The server had a problem. Please try again.", status);
  return new ApiError(`Request failed (${status})`, status);
}

export async function api(path, { method = "GET", body } = {}) {
  const headers = { Accept: "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(`/api${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError("Cannot reach the server. Check your connection.", 0);
  }

  if (res.status === 401 && token) {
    clearSession();
  }
  if (res.status === 204) return null;

  let data = null;
  try {
    data = await res.json();
  } catch {

  }
  if (!res.ok) throw parseError(res.status, data);
  return data;
}

export const Meetups = {
  list: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null && v !== false));
    return api(`/meetups${qs.size ? `?${qs}` : ""}`);
  },
  games: () => api("/games"),
  get: (id) => api(`/meetups/${encodeURIComponent(id)}`),
  create: (data) => api("/meetups", { method: "POST", body: data }),
  update: (id, data) => api(`/meetups/${encodeURIComponent(id)}`, { method: "PUT", body: data }),
  remove: (id) => api(`/meetups/${encodeURIComponent(id)}`, { method: "DELETE" }),
  join: (id) => api(`/meetups/${encodeURIComponent(id)}/join`, { method: "POST" }),
  leave: (id) => api(`/meetups/${encodeURIComponent(id)}/join`, { method: "DELETE" }),
  joinWaitlist: (id) => api(`/meetups/${encodeURIComponent(id)}/waitlist`, { method: "POST" }),
  leaveWaitlist: (id) => api(`/meetups/${encodeURIComponent(id)}/waitlist`, { method: "DELETE" }),
};

export const Telegram = {
  link: () => api("/telegram/link", { method: "POST" }),
  unlink: () => api("/telegram/link", { method: "DELETE" }),
};

export const Auth = {
  login: (email, password) => api("/auth/login", { method: "POST", body: { email, password } }),
  register: (data) => api("/auth/register", { method: "POST", body: data }),
  me: () => api("/auth/me"),
};
