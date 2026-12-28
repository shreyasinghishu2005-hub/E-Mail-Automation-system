import React, { useEffect, useState } from "react";
import { Check, Clock, Plus, Sparkles, X } from "lucide-react";
import { api } from "../api";
import { formatCategory, formatRelativeTime } from "../utils";

export function FollowupsView({ activeProvider, onActionDone, showToast }) {
  const [items, setItems] = useState([]);
  const [emails, setEmails] = useState([]);
  const [filter, setFilter] = useState("pending");
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);

  const [emailId, setEmailId] = useState("");
  const [title, setTitle] = useState("");
  const [reason, setReason] = useState("");
  const [dueHours, setDueHours] = useState("48");

  const load = async () => {
    setLoading(true);
    try {
      const [fuData, emData] = await Promise.all([api.getFollowups(filter), api.getEmails()]);
      setItems(fuData);
      setEmails(emData);
      if (!emailId && emData.length > 0) setEmailId(String(emData[0].id));
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [filter]);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!emailId || !title.trim()) return;
    try {
      await api.createFollowup({
        email_id: Number(emailId),
        title: title.trim(),
        reason: reason.trim() || null,
        due_in_hours: Number(dueHours || 48),
      });
      setTitle("");
      setReason("");
      setShowCreate(false);
      await load();
      onActionDone();
      showToast("Follow-up scheduled.");
    } catch (err) {
      showToast(err.message, true);
    }
  };

  const runAction = async (fn, successMsg) => {
    try {
      await fn();
      await load();
      onActionDone();
      showToast(successMsg);
    } catch (err) {
      showToast(err.message, true);
    }
  };

  return (
    <>
      <div className="filters-bar" style={{ justifyContent: "space-between" }}>
        <div style={{ display: "flex", gap: 8 }}>
          {["pending", "completed", "dismissed", "all"].map((st) => (
            <button
              key={st}
              className={`btn btn-sm ${filter === st ? "btn-primary" : ""}`}
              onClick={() => setFilter(st)}
            >
              {st.charAt(0).toUpperCase() + st.slice(1)}
            </button>
          ))}
        </div>
        <button className="btn btn-primary btn-sm" onClick={() => setShowCreate((v) => !v)}>
          <Plus size={14} /> Schedule Follow-up
        </button>
      </div>

      {showCreate && (
        <form className="card" onSubmit={handleCreate} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <h3 className="card-title">New Follow-up Reminder</h3>
          <div className="grid-2">
            <div className="form-field">
              <label>Email Thread</label>
              <select className="select" value={emailId} onChange={(e) => setEmailId(e.target.value)}>
                {emails.map((em) => (
                  <option key={em.id} value={em.id}>
                    #{em.id} — {em.subject} ({em.sender_email})
                  </option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label>Due In (Hours)</label>
              <input
                className="input"
                type="number"
                min="1"
                value={dueHours}
                onChange={(e) => setDueHours(e.target.value)}
              />
            </div>
          </div>
          <div className="form-field">
            <label>Follow-up Title</label>
            <input
              className="input"
              required
              placeholder="e.g., Check if sponsor reviewed deck"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>
          <div className="form-field">
            <label>Reason / Context</label>
            <input
              className="input"
              placeholder="Optional notes for AI follow-up draft"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </div>
          <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
            <button type="button" className="btn btn-sm" onClick={() => setShowCreate(false)}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary btn-sm">
              Save Reminder
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="card">Loading follow-ups...</div>
      ) : items.length === 0 ? (
        <div className="card muted">No follow-ups in this view.</div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {items.map((fu) => {
            const isOverdue = fu.status === "pending" && new Date(fu.due_at).getTime() <= Date.now();
            return (
              <div key={fu.id} className="card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
                  <div>
                    <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 6 }}>
                      <span className={`badge ${isOverdue ? "prio-urgent" : "prio-normal"}`}>
                        <Clock size={12} /> {isOverdue ? `Overdue (${formatRelativeTime(fu.due_at)})` : `Due ${formatRelativeTime(fu.due_at)}`}
                      </span>
                      {fu.email && (
                        <span className={`badge cat-${fu.email.category}`}>
                          {formatCategory(fu.email.category)}
                        </span>
                      )}
                      <span className="mono" style={{ fontSize: 12, color: "var(--text-dim)" }}>
                        {fu.status}
                      </span>
                    </div>
                    <strong style={{ fontSize: 15 }}>{fu.title}</strong>
                    {fu.email && (
                      <div className="muted" style={{ fontSize: 12 }}>
                        Thread: {fu.email.subject} ({fu.email.sender_email})
                      </div>
                    )}
                    {fu.reason && (
                      <div style={{ fontSize: 13, color: "#cbd5e1", marginTop: 4 }}>{fu.reason}</div>
                    )}
                  </div>

                  {fu.status === "pending" && (
                    <div style={{ display: "flex", gap: 8, alignItems: "flex-start", flexWrap: "wrap" }}>
                      <button
                        className="btn btn-sm"
                        onClick={() =>
                          runAction(
                            () => api.generateFollowupDraft(fu.id, activeProvider),
                            "Generated AI follow-up nudge."
                          )
                        }
                      >
                        <Sparkles size={13} /> Draft Nudge
                      </button>
                      <button
                        className="btn btn-sm"
                        onClick={() => runAction(() => api.snoozeFollowup(fu.id, 24), "Snoozed +24h.")}
                      >
                        Snooze +24h
                      </button>
                      <button
                        className="btn btn-success btn-sm"
                        onClick={() => runAction(() => api.completeFollowup(fu.id), "Follow-up completed.")}
                      >
                        <Check size={13} /> Done
                      </button>
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={() => runAction(() => api.dismissFollowup(fu.id), "Follow-up dismissed.")}
                      >
                        <X size={13} />
                      </button>
                    </div>
                  )}
                </div>

                {fu.reminder_draft && (
                  <div className="email-original-box" style={{ maxHeight: 160 }}>
                    {fu.reminder_draft}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </>
  );
}
