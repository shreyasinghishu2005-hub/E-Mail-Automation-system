import React from "react";
import { AlertCircle, CheckCircle2, Clock, Inbox, Send } from "lucide-react";
import { formatCategory, formatRelativeTime } from "../utils";

export function DashboardView({ overview, logs, onNavigate }) {
  if (!overview) {
    return <div className="card">Loading mailbox overview...</div>;
  }

  const total = overview.total_emails || 1;
  const categories = [
    { key: "business_sponsorship", shade: "#1f2937" },
    { key: "hackers_unity", shade: "#4b5563" },
    { key: "personal", shade: "#6b7280" },
    { key: "newsletter_noise", shade: "#9ca3af" },
    { key: "other", shade: "#d1d5db" },
  ];

  const priorities = [
    { key: "urgent", label: "Urgent", shade: "#b42318" },
    { key: "high", label: "High", shade: "#374151" },
    { key: "normal", label: "Normal", shade: "#1a73e8" },
    { key: "low", label: "Low", shade: "#9ca3af" },
  ];

  return (
    <>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">
            Total Messages <Inbox size={15} />
          </div>
          <div className="kpi-value">{overview.total_emails}</div>
          <div className="kpi-sub">Avg classifier confidence: {overview.avg_confidence}%</div>
        </div>

        <div className="kpi-card" style={{ cursor: "pointer" }} onClick={() => onNavigate("approvals")}>
          <div className="kpi-label">
            Needs Review <CheckCircle2 size={15} />
          </div>
          <div className="kpi-value" style={{ color: "var(--accent)" }}>
            {overview.pending_approval_count}
          </div>
          <div className="kpi-sub">Drafts waiting for approval</div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">
            Urgent & High <AlertCircle size={15} />
          </div>
          <div className="kpi-value">{overview.urgent_or_high_count}</div>
          <div className="kpi-sub">Priority threads</div>
        </div>

        <div className="kpi-card" style={{ cursor: "pointer" }} onClick={() => onNavigate("followups")}>
          <div className="kpi-label">
            Due Follow-ups <Clock size={15} />
          </div>
          <div className="kpi-value">{overview.due_followups_count}</div>
          <div className="kpi-sub">{overview.pending_followups_count} scheduled</div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">
            Sent Replies <Send size={15} />
          </div>
          <div className="kpi-value">{overview.sent_count}</div>
          <div className="kpi-sub">Approval rate: {overview.approval_rate}%</div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Inbox by Category</h3>
          </div>
          {categories.map((cat) => {
            const count = overview.by_category[cat.key] || 0;
            const pct = Math.round((count / total) * 100);
            return (
              <div key={cat.key} className="bar-row">
                <div className="bar-row-meta">
                  <span>{formatCategory(cat.key)}</span>
                  <span className="muted">
                    {count} ({pct}%)
                  </span>
                </div>
                <div className="bar-track">
                  <div className="bar-fill" style={{ width: `${pct}%`, background: cat.shade }} />
                </div>
              </div>
            );
          })}
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Priority Breakdown</h3>
          </div>
          {priorities.map((p) => {
            const count = overview.by_priority[p.key] || 0;
            const pct = Math.round((count / total) * 100);
            return (
              <div key={p.key} className="bar-row">
                <div className="bar-row-meta">
                  <span>{p.label}</span>
                  <span className="muted">
                    {count} ({pct}%)
                  </span>
                </div>
                <div className="bar-track">
                  <div className="bar-fill" style={{ width: `${pct}%`, background: p.shade }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Recent Mailbox Activity</h3>
          <button className="btn btn-sm" onClick={() => onNavigate("logs")}>
            View All Activity
          </button>
        </div>
        {logs.length === 0 ? (
          <div className="muted">No activity recorded yet.</div>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Module</th>
                  <th>Event</th>
                  <th>Summary</th>
                </tr>
              </thead>
              <tbody>
                {logs.slice(0, 8).map((log) => (
                  <tr key={log.id}>
                    <td className="muted">{formatRelativeTime(log.created_at)}</td>
                    <td className="mono">{log.module}</td>
                    <td>
                      <span className={`badge ${log.status === "error" ? "prio-urgent" : ""}`}>
                        {log.action}
                      </span>
                    </td>
                    <td>{log.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
