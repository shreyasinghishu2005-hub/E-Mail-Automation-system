import React, { useEffect, useState } from "react";
import { FileEdit, RefreshCw, Search } from "lucide-react";
import { api } from "../api";
import { formatCategory, formatRelativeTime, getAvatarStyle, getInitials } from "../utils";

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
      showToast("Message triage updated.");
    } catch (err) {
      showToast(err.message, true);
    }
  };

  const handleGenerateDraft = async (emailId) => {
    try {
      await api.generateDraftForEmail(emailId, activeProvider);
      await loadEmails();
      onActionDone();
      showToast("Reply draft added to Approval Queue.");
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
            placeholder="Search mail by sender, subject, or body..."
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

      <div className="card" style={{ padding: 0, overflow: "hidden" }}>
        {loading ? (
          <div style={{ padding: 18 }}>Loading mail...</div>
        ) : emails.length === 0 ? (
          <div className="muted" style={{ padding: 18 }}>
            No messages match this filter.
          </div>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>From</th>
                  <th>Subject</th>
                  <th>Category</th>
                  <th>Priority</th>
                  <th>Status</th>
                  <th>Date</th>
                </tr>
              </thead>
              <tbody>
                {emails.map((em) => (
                  <tr
                    key={em.id}
                    style={{
                      cursor: "pointer",
                      background: selectedEmail?.id === em.id ? "var(--bg-active)" : "transparent",
                    }}
                    onClick={() => setSelectedEmail(em)}
                  >
                    <td>
                      <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
                        <span className="avatar avatar-sm" style={getAvatarStyle(em.sender_email)}>
                          {getInitials(em.sender_name, em.sender_email)}
                        </span>
                        <div>
                          <div style={{ fontWeight: 600, color: "var(--text-strong)" }}>
                            {em.sender_name || em.sender_email}
                          </div>
                          <div className="muted" style={{ fontSize: 12 }}>
                            {em.sender_email}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600, color: "var(--text-strong)" }}>{em.subject}</div>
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
        <div className="mail-thread-card">
          <div className="mail-thread-header" style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
            <div>
              <h3 style={{ margin: 0, fontSize: 16.5, color: "var(--text-strong)" }}>
                {selectedEmail.subject}
              </h3>
              <div className="muted" style={{ fontSize: 12.5, marginTop: 4 }}>
                From {selectedEmail.sender_name} &lt;{selectedEmail.sender_email}&gt; • {selectedEmail.source}
              </div>
            </div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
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
                <FileEdit size={14} /> Draft Reply
              </button>
            </div>
          </div>

          <div className="mail-body-paper" style={{ borderBottom: "none" }}>
            {selectedEmail.body_text}
          </div>
        </div>
      )}
    </>
  );
}
