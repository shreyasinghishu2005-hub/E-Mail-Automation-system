import React from "react";
import { AlertTriangle, CheckCircle2, Clock, MailCheck, Send, Sparkles } from "lucide-react";
import { formatCategory, formatRelativeTime } from "../utils";

export function DashboardView({ overview, logs, onNavigate }) {
  if (!overview) {
    return <div className="card">Loading automation metrics...</div>;
  }

  const total = overview.total_emails || 1;
  const categories = [
    { key: "business_sponsorship", color: "#f59e0b" },
    { key: "hackers_unity", color: "#8b5cf6" },
    { key: "personal", color: "#10b981" },
    { key: "newsletter_noise", color: "#64748b" },
    { key: "other", color: "#38bdf8" },
  ];

  const priorities = [
    { key: "urgent", label: "Urgent", color: "#ef4444" },
    { key: "high", label: "High", color: "#f97316" },
    { key: "normal", label: "Normal", color: "#3b82f6" },
    { key: "low", label: "Low", color: "#64748b" },
  ];

  return (
    <>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">
            Total Emails Processed <MailCheck size={15} />
          </div>
          <div className="kpi-value">{overview.total_emails}</div>
          <div className="kpi-sub">Avg classifier confidence: {overview.avg_confidence}%</div>
        </div>

        <div className="kpi-card" style={{ cursor: "pointer" }} onClick={() => onNavigate("approvals")}>
          <div className="kpi-label">
            Pending Manual Review <Sparkles size={15} color="#a5b4fc" />
          </div>
          <div className="kpi-value" style={{ color: "#a5b4fc" }}>
            {overview.pending_approval_count}
          </div>
          <div className="kpi-sub">Awaiting your approval before sending</div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">
            Urgent & High Priority <AlertTriangle size={15} color="#fca5a5" />
          </div>
          <div className="kpi-value" style={{ color: "#fdba74" }}>
            {overview.urgent_or_high_count}
          </div>
          <div className="kpi-sub">Priority Manager escalations</div>
        </div>

        <div className="kpi-card" style={{ cursor: "pointer" }} onClick={() => onNavigate("followups")}>
          <div className="kpi-label">
            Due Follow-ups <Clock size={15} color="#fcd34d" />
          </div>
          <div className="kpi-value" style={{ color: "#fcd34d" }}>
            {overview.due_followups_count}
          </div>
          <div className="kpi-sub">{overview.pending_followups_count} total scheduled</div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">
            Approved & Sent <Send size={15} color="#6ee7b7" />
          </div>
          <div className="kpi-value" style={{ color: "#6ee7b7" }}>
            {overview.sent_count}
          </div>
          <div className="kpi-sub">Approval rate: {overview.approval_rate}%</div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Live 5-Stage Automation Architecture</h3>
          <span className="badge cat-personal">
            <CheckCircle2 size={12} /> Policy: Manual Approval Required
          </span>
        </div>
        <div className="pipeline-steps">
          <div className="pipeline-node">
            <strong>1. Email Reader</strong>
            <span>Gmail API sync & n8n webhook ingestion</span>
            <span className="mono">{overview.total_emails} ingested</span>
          </div>
          <div className="pipeline-node">
            <strong>2. Classifier & Priority</strong>
            <span>Categorizes Personal, Hacker's Unity & Sponsorship</span>
            <span className="mono">{overview.urgent_or_high_count} high/urgent</span>
          </div>
          <div className="pipeline-node">
            <strong>3. AI Response Engine</strong>
            <span>Drafts via {overview.active_ai_provider.toUpperCase()} + category personas</span>
            <span className="mono">{overview.avg_confidence}% avg confidence</span>
          </div>
          <div className="pipeline-node" style={{ borderColor: "rgba(99,102,241,0.5)" }}>
            <strong>4B. Manual Review Gate</strong>
            <span>Human edits, regenerates, or approves drafts</span>
            <span className="mono">{overview.pending_approval_count} awaiting review</span>
          </div>
          <div className="pipeline-node">
            <strong>5. Sender & Follow-ups</strong>
            <span>Sends via Gmail & tracks scheduled follow-ups</span>
            <span className="mono">{overview.sent_count} sent / {overview.pending_followups_count} follow-ups</span>
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Emails by Purpose / Category</h3>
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
                  <div className="bar-fill" style={{ width: `${pct}%`, background: cat.color }} />
                </div>
              </div>
            );
          })}
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Priority Distribution</h3>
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
                  <div className="bar-fill" style={{ width: `${pct}%`, background: p.color }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Recent Automation Activity</h3>
          <button className="btn btn-sm" onClick={() => onNavigate("logs")}>
            View Full Audit Trail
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
                  <th>Action</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {logs.slice(0, 8).map((log) => (
                  <tr key={log.id}>
                    <td className="muted">{formatRelativeTime(log.created_at)}</td>
                    <td className="mono">{log.module}</td>
                    <td>
                      <span className={`badge ${log.status === "error" ? "prio-urgent" : "cat-personal"}`}>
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
