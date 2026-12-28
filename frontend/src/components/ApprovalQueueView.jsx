import React, { useEffect, useState } from "react";
import { BookmarkCheck, RefreshCw, Send, Sparkles, XCircle } from "lucide-react";
import { api } from "../api";
import { formatCategory, formatRelativeTime } from "../utils";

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
      showToast("Draft edits saved locally.");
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
      showToast(`Generated v${newDraft.version} via ${newDraft.ai_provider.toUpperCase()}.`);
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
          ? `Saved draft to Gmail (${res.execution_mode}).`
          : `Approved & sent reply (${res.execution_mode})!`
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
        review_notes: reviewNotes || "Dismissed in approval queue",
        archive_email: true,
      });
      showToast("Draft rejected and email archived.");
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
        <div className="card">Loading drafts awaiting approval...</div>
      ) : items.length === 0 ? (
        <div className="card">
          <h3 className="card-title">All Caught Up</h3>
          <p className="muted" style={{ marginBottom: 0 }}>
            No AI drafts are pending manual approval. Click "Simulate Incoming Email" or sync Gmail to process new emails.
          </p>
        </div>
      ) : (
        <div className="approval-layout">
          <div className="queue-list">
            {items.map((item) => (
              <button
                key={item.draft.id}
                className={`queue-item ${item.draft.id === selectedId ? "selected" : ""}`}
                onClick={() => selectItem(item)}
              >
                <div className="queue-item-top">
                  <span className={`badge cat-${item.email.category}`}>
                    {formatCategory(item.email.category)}
                  </span>
                  <span className={`badge prio-${item.email.priority}`}>
                    {item.email.priority.toUpperCase()} ({item.email.priority_score})
                  </span>
                </div>
                <div className="queue-item-subject">{item.email.subject}</div>
                <div className="queue-item-sender">
                  {item.email.sender_name || item.email.sender_email} • {formatRelativeTime(item.email.received_at)}
                </div>
                <div style={{ marginTop: 6, fontSize: 11, color: "var(--text-dim)" }}>
                  Draft v{item.draft.version} • {item.draft.ai_provider.toUpperCase()} ({item.draft.ai_model})
                </div>
              </button>
            ))}
          </div>

          {selected && (
            <div className="card" style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              <div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center", marginBottom: 8 }}>
                  <span className={`badge cat-${selected.email.category}`}>
                    {formatCategory(selected.email.category)}
                  </span>
                  <span className={`badge prio-${selected.email.priority}`}>
                    {selected.email.priority.toUpperCase()} • Score {selected.email.priority_score}/100
                  </span>
                  <span className="badge cat-other">Intent: {selected.email.intent}</span>
                  <span className="badge cat-other">
                    Confidence: {Math.round(selected.email.confidence * 100)}%
                  </span>
                </div>

                <h3 style={{ margin: "4px 0", fontSize: 17 }}>{selected.email.subject}</h3>
                <div className="muted" style={{ fontSize: 13 }}>
                  From: <strong>{selected.email.sender_name || "Unknown"}</strong> &lt;{selected.email.sender_email}&gt;
                </div>

                {selected.email.ai_summary && (
                  <p style={{ margin: "10px 0 6px", fontSize: 13, color: "#cbd5e1" }}>
                    <strong>AI Summary:</strong> {selected.email.ai_summary}
                  </p>
                )}

                <div className="reason-list">
                  {(selected.email.priority_reasons || []).map((reason, idx) => (
                    <span key={idx} className="reason-chip">
                      {reason}
                    </span>
                  ))}
                </div>
              </div>

              <div>
                <label style={{ fontSize: 12, color: "var(--text-muted)", fontWeight: 600 }}>
                  Incoming Email Content
                </label>
                <div className="email-original-box" style={{ marginTop: 6 }}>
                  {selected.email.body_text}
                </div>
              </div>

              <div style={{ borderTop: "1px solid var(--border)", paddingTop: 14 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                  <strong style={{ fontSize: 14 }}>
                    AI Proposed Reply (v{selected.draft.version} • {selected.draft.ai_provider.toUpperCase()})
                  </strong>
                  <span className="muted" style={{ fontSize: 12 }}>
                    Tone: {selected.draft.tone}
                  </span>
                </div>

                {selected.draft.rationale && (
                  <div style={{ fontSize: 12, color: "#93c5fd", marginBottom: 10 }}>
                    <Sparkles size={13} style={{ verticalAlign: "middle", marginRight: 5 }} />
                    {selected.draft.rationale}
                  </div>
                )}

                <div className="form-field" style={{ marginBottom: 10 }}>
                  <label>Reply Subject</label>
                  <input
                    className="input"
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                  />
                </div>

                <div className="form-field" style={{ marginBottom: 10 }}>
                  <label>Reply Body (Editable before Approval)</label>
                  <textarea
                    className="textarea"
                    rows={8}
                    value={bodyText}
                    onChange={(e) => setBodyText(e.target.value)}
                  />
                </div>

                <div className="form-field" style={{ marginBottom: 12 }}>
                  <label>Reviewer Notes (Internal Audit Log)</label>
                  <input
                    className="input"
                    placeholder="Optional approval or rejection notes..."
                    value={reviewNotes}
                    onChange={(e) => setReviewNotes(e.target.value)}
                  />
                </div>

                <div
                  style={{
                    display: "flex",
                    gap: 8,
                    flexWrap: "wrap",
                    alignItems: "center",
                    padding: 12,
                    borderRadius: "var(--radius-sm)",
                    background: "var(--bg-input)",
                    border: "1px solid var(--border)",
                    marginBottom: 14,
                  }}
                >
                  <select
                    className="select"
                    value={regenProvider}
                    onChange={(e) => setRegenProvider(e.target.value)}
                  >
                    <option value="gemini">Google Gemini</option>
                    <option value="openai">OpenAI</option>
                  </select>
                  <input
                    className="input"
                    style={{ flex: 1, minWidth: 220 }}
                    placeholder="Regenerate instruction (e.g., Make it shorter, mention $8k tier)"
                    value={regenInstruction}
                    onChange={(e) => setRegenInstruction(e.target.value)}
                  />
                  <button className="btn btn-sm" onClick={handleRegenerate} disabled={busy}>
                    <Sparkles size={14} /> Regenerate Draft
                  </button>
                </div>

                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
                  <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                    <label style={{ fontSize: 12, color: "var(--text-muted)" }}>Auto Follow-up:</label>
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
                      <XCircle size={15} /> Reject & Archive
                    </button>
                    <button
                      className="btn"
                      onClick={() => handleApproveAndSend(true)}
                      disabled={busy}
                    >
                      <BookmarkCheck size={15} /> Save to Gmail Draft
                    </button>
                    <button
                      className="btn btn-success"
                      onClick={() => handleApproveAndSend(false)}
                      disabled={busy}
                    >
                      <Send size={15} /> Approve & Send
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
