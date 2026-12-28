import React from "react";
import {
  Activity,
  CheckSquare,
  Clock,
  Inbox,
  LayoutDashboard,
  Mail,
  PlusCircle,
  Settings,
  ShieldCheck,
} from "lucide-react";

export function Sidebar({
  activeTab,
  onSelectTab,
  pendingCount,
  dueFollowupsCount,
  overview,
  onOpenSimulate,
}) {
  const navItems = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "approvals", label: "Approval Queue", icon: CheckSquare, badge: pendingCount },
    { id: "inbox", label: "Inbox & Triage", icon: Inbox },
    {
      id: "followups",
      label: "Follow-ups",
      icon: Clock,
      badge: dueFollowupsCount,
      warn: dueFollowupsCount > 0,
    },
    { id: "logs", label: "Audit Logs", icon: Activity },
    { id: "settings", label: "Settings & Rules", icon: Settings },
  ];

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-icon">
          <Mail size={20} />
        </div>
        <div>
          <h1>Mail Automation</h1>
          <span>All-in-One AI Console</span>
        </div>
      </div>

      <button className="btn btn-primary" onClick={onOpenSimulate}>
        <PlusCircle size={16} />
        Simulate Incoming Email
      </button>

      <nav className="nav-list">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              className={`nav-btn ${activeTab === item.id ? "active" : ""}`}
              onClick={() => onSelectTab(item.id)}
            >
              <span className="nav-btn-left">
                <Icon size={16} />
                <span>{item.label}</span>
              </span>
              {item.badge > 0 && (
                <span className={`count-pill ${item.warn ? "warn" : ""}`}>{item.badge}</span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <div className="policy-box">
          <div style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 700, marginBottom: 4 }}>
            <ShieldCheck size={15} />
            Manual Approval Gate
          </div>
          AI generates reply drafts for every message, and zero emails are sent without your approval.
        </div>
        {overview && (
          <div style={{ fontSize: 12, color: "var(--text-muted)", padding: "0 4px" }}>
            <div>
              Active LLM: <strong style={{ color: "#fff" }}>{overview.active_ai_provider.toUpperCase()}</strong>
            </div>
            <div>
              Gmail:{" "}
              <strong style={{ color: overview.gmail_connected ? "#6ee7b7" : "#fcd34d" }}>
                {overview.gmail_connected ? overview.gmail_account || "Connected" : "Simulation Mode"}
              </strong>
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
