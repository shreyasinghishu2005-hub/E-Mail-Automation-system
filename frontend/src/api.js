const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(detail);
  }

  return res.json();
}

export const api = {
  getOverview: () => request("/analytics/overview"),
  getLogs: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.module) qs.set("module", params.module);
    if (params.status) qs.set("status", params.status);
    if (params.limit) qs.set("limit", String(params.limit));
    const query = qs.toString();
    return request(`/analytics/logs${query ? `?${query}` : ""}`);
  },

  getEmails: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.category) qs.set("category", params.category);
    if (params.priority) qs.set("priority", params.priority);
    if (params.status) qs.set("status", params.status);
    if (params.search) qs.set("search", params.search);
    const query = qs.toString();
    return request(`/emails${query ? `?${query}` : ""}`);
  },
  simulateEmail: (payload) =>
    request("/emails/simulate", { method: "POST", body: JSON.stringify(payload) }),
  syncGmail: () => request("/emails/sync-gmail", { method: "POST" }),
  triageEmail: (emailId, payload) =>
    request(`/emails/${emailId}/triage`, { method: "PATCH", body: JSON.stringify(payload) }),
  generateDraftForEmail: (emailId, aiProvider) =>
    request(`/emails/${emailId}/generate-draft${aiProvider ? `?ai_provider=${aiProvider}` : ""}`, {
      method: "POST",
    }),

  getDrafts: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.status) qs.set("status", params.status);
    if (params.category) qs.set("category", params.category);
    if (params.priority) qs.set("priority", params.priority);
    const query = qs.toString();
    return request(`/drafts${query ? `?${query}` : ""}`);
  },
  updateDraft: (draftId, payload) =>
    request(`/drafts/${draftId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  regenerateDraft: (draftId, payload) =>
    request(`/drafts/${draftId}/regenerate`, { method: "POST", body: JSON.stringify(payload) }),
  approveAndSendDraft: (draftId, payload) =>
    request(`/drafts/${draftId}/approve-send`, { method: "POST", body: JSON.stringify(payload) }),
  rejectDraft: (draftId, payload) =>
    request(`/drafts/${draftId}/reject`, { method: "POST", body: JSON.stringify(payload) }),

  getFollowups: (status = "all") =>
    request(`/followups${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  createFollowup: (payload) =>
    request("/followups", { method: "POST", body: JSON.stringify(payload) }),
  completeFollowup: (id) => request(`/followups/${id}/complete`, { method: "POST" }),
  dismissFollowup: (id) => request(`/followups/${id}/dismiss`, { method: "POST" }),
  snoozeFollowup: (id, hours = 24) =>
    request(`/followups/${id}/snooze`, {
      method: "POST",
      body: JSON.stringify({ snooze_hours: hours }),
    }),
  generateFollowupDraft: (id, aiProvider) =>
    request(`/followups/${id}/generate-draft`, {
      method: "POST",
      body: JSON.stringify({ ai_provider: aiProvider || null }),
    }),

  getSettings: () => request("/settings"),
  updateSettings: (payload) =>
    request("/settings", { method: "PUT", body: JSON.stringify(payload) }),
  createRule: (payload) =>
    request("/settings/rules", { method: "POST", body: JSON.stringify(payload) }),
  toggleRule: (id) => request(`/settings/rules/${id}/toggle`, { method: "PATCH" }),
  deleteRule: (id) => request(`/settings/rules/${id}`, { method: "DELETE" }),

  getGmailStatus: () => request("/gmail/status"),
  getGmailAuthUrl: () => request("/gmail/auth-url"),
  disconnectGmail: () => request("/gmail/disconnect", { method: "POST" }),

  getConnectorStatus: () => request("/connectors/status"),
  testImapConnector: (payload) =>
    request("/connectors/imap/test", { method: "POST", body: JSON.stringify(payload) }),
  connectImapConnector: (payload) =>
    request("/connectors/imap/connect", { method: "POST", body: JSON.stringify(payload) }),
  disconnectImapConnector: () => request("/connectors/imap/disconnect", { method: "POST" }),
  saveGmailOAuthConfig: (payload) =>
    request("/connectors/gmail-oauth/config", { method: "POST", body: JSON.stringify(payload) }),
  syncConnectedMail: () => request("/connectors/sync", { method: "POST" }),
};
