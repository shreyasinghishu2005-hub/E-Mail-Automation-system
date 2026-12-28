import React, { useEffect, useState } from "react";
import { BookmarkCheck, RefreshCw, RotateCw, Send, Trash2 } from "lucide-react";
import { api } from "../api";
import { formatCategory, formatRelativeTime, getAvatarStyle, getInitials } from "../utils";

export function ApprovalQueueView({ activeProvider, onActionDone, showToast }) {
  const [items, setItems] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [categoryFilter, setCategoryFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [subject, setSubject] = useState("");
  const [bodyText, setBodyText] = useState("");
  const [reviewNotes, setReviewNotes] = useState("");
  const [regenInstruction, setRegenInstruction] = useState("");
  const [regenProvider, setRegenProvider] = useState(activeProvider || "gemini");
  const [followupHours, setFollowupHours] = useState("48");

  const loadQueue = async () => {
    setLoading(true);
    try {
      const data = await api.getDrafts({
        status: "pending_approval",
        category: categoryFilter,
        priority: priorityFilter,
      });
      setItems(data);
      if (data.length > 0) {
        const currentExists = data.some((x) => x.draft.id === selectedId);
        const target = currentExists ? data.find((x) => x.draft.id === selectedId) : data[0];
        setSelectedId(target.draft.id);
        setSubject(target.draft.subject);
        setBodyText(target.draft.body_text);
        setReviewNotes(target.draft.review_notes || "");
      } else {
        setSelectedId(null);
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQueue();
  }, [categoryFilter, priorityFilter]);

  useEffect(() => {
    if (activeProvider) setRegenProvider(activeProvider);
  }, [activeProvider]);

  const selected = items.find((x) => x.draft.id === selectedId) || null;

  const selectItem = (item) => {
    setSelectedId(item.draft.id);
    setSubject(item.draft.subject);
    setBodyText(item.draft.body_text);
    setReviewNotes(item.draft.review_notes || "");
    setRegenInstruction("");
  };

  const handleSaveEdits = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      await api.updateDraft(selected.draft.id, {
        subject,
        body_text: bodyText,
        review_notes: reviewNotes,
      });
      showToast("Draft changes saved.");
      await loadQueue();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  const handleRegenerate = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      const newDraft = await api.regenerateDraft(selected.draft.id, {
        ai_provider: regenProvider,
        instruction: regenInstruction || null,
      });
      setSelectedId(newDraft.id);
      setRegenInstruction("");
      showToast(`Rewrote draft v${newDraft.version} (${newDraft.ai_provider.toUpperCase()}).`);
      await loadQueue();
      onActionDone();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  const handleApproveAndSend = async (saveDraftOnly = false) => {
    if (!selected) return;
    setBusy(true);
    try {
      const res = await api.approveAndSendDraft(selected.draft.id, {
        subject,
        body_text: bodyText,
        reviewed_by: "Owner",
        review_notes: reviewNotes || null,
        schedule_followup_hours: !saveDraftOnly && followupHours ? Number(followupHours) : null,
        save_draft_only: saveDraftOnly,
      });
      showToast(
        saveDraftOnly
          ? `Saved to Gmail Drafts (${res.execution_mode}).`
          : `Reply sent (${res.execution_mode}).`
      );
      await loadQueue();
      onActionDone();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  const handleReject = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      await api.rejectDraft(selected.draft.id, {
        reviewed_by: "Owner",
        review_notes: reviewNotes || "Dismissed in review",
        archive_email: true,
      });
      showToast("Draft discarded and message archived.");
      await loadQueue();
      onActionDone();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <div className="filters-bar">
        <select
          className="select"
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
        >
          <option value="">All Categories</option>
          <option value="business_sponsorship">Business & Sponsorship</option>
          <option value="hackers_unity">Hacker's Unity</option>
          <option value="personal">Personal</option>
          <option value="other">Other</option>
        </select>

        <select
          className="select"
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
        >
          <option value="">All Priorities</option>
          <option value="urgent">Urgent</option>
          <option value="high">High</option>
          <option value="normal">Normal</option>
          <option value="low">Low</option>
        </select>

        <button className="btn btn-sm" onClick={loadQueue} disabled={loading}>
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      {loading ? (
        <div className="card">Loading drafts...</div>
      ) : items.length === 0 ? (
        <div className="card">
          <h3 className="card-title">Inbox Review Clear</h3>
          <p className="muted" style={{ marginBottom: 0 }}>
            No reply drafts are awaiting review. Use "Test Incoming Email" or sync Gmail to inspect new mail.
          </p>
        </div>
      ) : (
        <div className="approval-layout">
          <div className="mail-list-panel">
            {items.map((item) => (
              <button
                key={item.draft.id}
                className={`queue-item ${item.draft.id === selectedId ? "selected" : ""}`}
                onClick={() => selectItem(item)}
              >
                <div className="queue-item-top">
                  <div className="queue-item-sender">
                    <span className="avatar avatar-sm" style={getAvatarStyle(item.email.sender_email)}>
                      {getInitials(item.email.sender_name, item.email.sender_email)}
                    </span>
                    <span>{item.email.sender_name || item.email.sender_email}</span>
                  </div>
                  <span className="muted" style={{ fontSize: 11.5 }}>
                    {formatRelativeTime(item.email.received_at)}
                  </span>
                </div>
                <div className="queue-item-subject">{item.email.subject}</div>
                <div className="queue-item-meta">
                  <span className={`badge cat-${item.email.category}`}>{formatCategory(item.email.category)}</span>
                  <span className={`badge prio-${item.email.priority}`}>
                    {item.email.priority.toUpperCase()}
                  </span>
                </div>
              </button>
            ))}
          </div>

          {selected && (
            <div className="mail-thread-card">
              <div className="mail-thread-header">
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 10 }}>
                  <span className={`badge cat-${selected.email.category}`}>
                    {formatCategory(selected.email.category)}
                  </span>
                  <span className={`badge prio-${selected.email.priority}`}>
                    {selected.email.priority.toUpperCase()} ({selected.email.priority_score})
                  </span>
                  <span className="badge">
                    Confidence {Math.round(selected.email.confidence * 100)}%
                  </span>
                </div>

                <h3 style={{ margin: 0, fontSize: 18, fontWeight: 600, color: "var(--text-strong)" }}>
                  {selected.email.subject}
                </h3>

                <div className="mail-sender-row">
                  <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
                    <span className="avatar" style={getAvatarStyle(selected.email.sender_email)}>
                      {getInitials(selected.email.sender_name, selected.email.sender_email)}
                    </span>
                    <div>
                      <div style={{ fontSize: 13.5, fontWeight: 600, color: "var(--text-strong)" }}>
                        {selected.email.sender_name || selected.email.sender_email}{" "}
                        <span className="muted" style={{ fontWeight: 400, fontSize: 12.5 }}>
                          &lt;{selected.email.sender_email}&gt;
                        </span>
                      </div>
                      <div className="muted" style={{ fontSize: 12 }}>
                        to me • {formatRelativeTime(selected.email.received_at)}
                      </div>
                    </div>
                  </div>
                </div>

                {selected.email.priority_reasons?.length > 0 && (
                  <div className="reason-list">
                    {selected.email.priority_reasons.map((reason, idx) => (
                      <span key={idx} className="reason-chip">
                        {reason}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div className="mail-body-paper">{selected.email.body_text}</div>

              <div className="composer-box">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, color: "var(--text-strong)" }}>
                    Draft Reply{" "}
                    <span className="muted" style={{ fontWeight: 400 }}>
                      (v{selected.draft.version} • {selected.draft.tone})
                    </span>
                  </div>
                  <span className="muted" style={{ fontSize: 12 }}>
                    Generated via {selected.draft.ai_provider.toUpperCase()}
                  </span>
                </div>

                <div className="composer-surface">
                  <div className="composer-row">
                    <span>To</span>
                    <div style={{ color: "var(--text-strong)" }}>{selected.email.sender_email}</div>
                  </div>
                  <div className="composer-row">
                    <span>Subject</span>
                    <input value={subject} onChange={(e) => setSubject(e.target.value)} />
                  </div>
                  <textarea
                    className="composer-textarea"
                    rows={8}
                    value={bodyText}
                    onChange={(e) => setBodyText(e.target.value)}
                  />
                </div>

                <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                  <select
                    className="select"
                    value={regenProvider}
                    onChange={(e) => setRegenProvider(e.target.value)}
                  >
                    <option value="gemini">Gemini</option>
                    <option value="openai">OpenAI</option>
                  </select>
                  <input
                    className="input"
                    style={{ flex: 1, minWidth: 210 }}
                    placeholder="Adjust draft (e.g., Make it shorter, mention Friday call)"
                    value={regenInstruction}
                    onChange={(e) => setRegenInstruction(e.target.value)}
                  />
                  <button className="btn btn-sm" onClick={handleRegenerate} disabled={busy}>
                    <RotateCw size={13} /> Rewrite
                  </button>
                </div>

                <div className="form-field">
                  <label>Review Note (Optional)</label>
                  <input
                    className="input"
                    placeholder="Internal note for activity log..."
                    value={reviewNotes}
                    onChange={(e) => setReviewNotes(e.target.value)}
                  />
                </div>

                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, paddingTop: 4 }}>
                  <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                    <label style={{ fontSize: 12.5, color: "var(--text-muted)" }}>Follow-up:</label>
                    <select
                      className="select"
                      value={followupHours}
                      onChange={(e) => setFollowupHours(e.target.value)}
                    >
                      <option value="">None</option>
                      <option value="24">In 24 hours</option>
                      <option value="48">In 48 hours</option>
                      <option value="72">In 3 days</option>
                      <option value="168">In 7 days</option>
                    </select>
                    <button className="btn btn-sm" onClick={handleSaveEdits} disabled={busy}>
                      Save Edits
                    </button>
                  </div>

                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <button className="btn btn-danger" onClick={handleReject} disabled={busy}>
                      <Trash2 size={14} /> Discard & Archive
                    </button>
                    <button
                      className="btn"
                      onClick={() => handleApproveAndSend(true)}
                      disabled={busy}
                    >
                      <BookmarkCheck size={14} /> Save Gmail Draft
                    </button>
                    <button
                      className="btn btn-primary"
                      onClick={() => handleApproveAndSend(false)}
                      disabled={busy}
                    >
                      <Send size={14} /> Approve & Send
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </>
  );
}
