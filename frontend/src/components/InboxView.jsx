import React, { useEffect, useState } from "react";
import { RefreshCw, Search, Sparkles } from "lucide-react";
import { api } from "../api";
import { formatCategory, formatRelativeTime } from "../utils";

export function InboxView({ activeProvider, onActionDone, showToast, onOpenApprovals }) {
  const [emails, setEmails] = useState([]);
  const [selectedEmail, setSelectedEmail] = useState(null);
  const [category, setCategory] = useState("");
  const [priority, setPriority] = useState("");
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const loadEmails = async () => {
    setLoading(true);
    try {
      const data = await api.getEmails({ category, priority, status, search });
      setEmails(data);
      if (selectedEmail) {
        const refreshed = data.find((e) => e.id === selectedEmail.id);
        setSelectedEmail(refreshed || null);
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEmails();
  }, [category, priority, status]);

  const handleTriageUpdate = async (emailId, patch) => {
    try {
      const updated = await api.triageEmail(emailId, patch);
      setSelectedEmail(updated);
      await loadEmails();
      onActionDone();
      showToast("Email triage updated.");
    } catch (err) {
      showToast(err.message, true);
    }
  };

  const handleGenerateDraft = async (emailId) => {
    try {
      await api.generateDraftForEmail(emailId, activeProvider);
      await loadEmails();
      onActionDone();
      showToast("AI draft generated and added to Approval Queue.");
      onOpenApprovals();
    } catch (err) {
      showToast(err.message, true);
    }
  };

  return (
    <>
      <div className="filters-bar">
        <div style={{ display: "flex", alignItems: "center", gap: 6, flex: 1, minWidth: 220 }}>
          <Search size={15} color="var(--text-muted)" />
          <input
            className="input"
            style={{ width: "100%" }}
            placeholder="Search sender, subject, or content..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadEmails()}
          />
        </div>
        <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All Categories</option>
          <option value="business_sponsorship">Business & Sponsorship</option>
          <option value="hackers_unity">Hacker's Unity</option>
          <option value="personal">Personal</option>
          <option value="newsletter_noise">Newsletter / Noise</option>
          <option value="other">Other</option>
        </select>
        <select className="select" value={priority} onChange={(e) => setPriority(e.target.value)}>
          <option value="">All Priorities</option>
          <option value="urgent">Urgent</option>
          <option value="high">High</option>
          <option value="normal">Normal</option>
          <option value="low">Low</option>
        </select>
        <select className="select" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="pending_approval">Pending Approval</option>
          <option value="sent">Sent</option>
          <option value="draft_saved_gmail">Saved to Gmail Draft</option>
          <option value="no_reply_needed">No Reply Needed</option>
          <option value="archived">Archived</option>
        </select>
        <button className="btn btn-sm" onClick={loadEmails}>
          <RefreshCw size={14} /> Search
        </button>
      </div>

      <div className="card">
        {loading ? (
          <div>Loading emails...</div>
        ) : emails.length === 0 ? (
          <div className="muted">No matching emails found.</div>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Sender</th>
                  <th>Subject & Summary</th>
                  <th>Category</th>
                  <th>Priority</th>
                  <th>Status</th>
                  <th>Received</th>
                </tr>
              </thead>
              <tbody>
                {emails.map((em) => (
                  <tr
                    key={em.id}
                    style={{
                      cursor: "pointer",
                      background: selectedEmail?.id === em.id ? "rgba(99,102,241,0.12)" : "transparent",
                    }}
                    onClick={() => setSelectedEmail(em)}
                  >
                    <td>
                      <div style={{ fontWeight: 600 }}>{em.sender_name || em.sender_email}</div>
                      <div className="muted" style={{ fontSize: 12 }}>
                        {em.sender_email}
                      </div>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{em.subject}</div>
                      <div className="muted" style={{ fontSize: 12 }}>
                        {em.ai_summary || em.snippet}
                      </div>
                    </td>
                    <td>
                      <span className={`badge cat-${em.category}`}>{formatCategory(em.category)}</span>
                    </td>
                    <td>
                      <span className={`badge prio-${em.priority}`}>{em.priority.toUpperCase()}</span>
                    </td>
                    <td className="mono">{em.status}</td>
                    <td className="muted">{formatRelativeTime(em.received_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedEmail && (
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="card-header" style={{ marginBottom: 0 }}>
            <div>
              <h3 className="card-title">{selectedEmail.subject}</h3>
              <div className="muted" style={{ fontSize: 12 }}>
                From {selectedEmail.sender_name} &lt;{selectedEmail.sender_email}&gt; • Source: {selectedEmail.source}
              </div>
            </div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <select
                className="select"
                value={selectedEmail.category}
                onChange={(e) => handleTriageUpdate(selectedEmail.id, { category: e.target.value })}
              >
                <option value="business_sponsorship">Business & Sponsorship</option>
                <option value="hackers_unity">Hacker's Unity</option>
                <option value="personal">Personal</option>
                <option value="newsletter_noise">Newsletter / Noise</option>
                <option value="other">Other</option>
              </select>
              <select
                className="select"
                value={selectedEmail.priority}
                onChange={(e) => handleTriageUpdate(selectedEmail.id, { priority: e.target.value })}
              >
                <option value="urgent">Urgent</option>
                <option value="high">High</option>
                <option value="normal">Normal</option>
                <option value="low">Low</option>
              </select>
              <button className="btn btn-primary btn-sm" onClick={() => handleGenerateDraft(selectedEmail.id)}>
                <Sparkles size={14} /> Generate AI Draft
              </button>
            </div>
          </div>

          <div className="email-original-box">{selectedEmail.body_text}</div>
        </div>
      )}
    </>
  );
}
