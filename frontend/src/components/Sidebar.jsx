import React from "react";
import {
  Activity,
  CheckSquare,
  Clock,
  Inbox,
  LayoutDashboard,
  Mail,
  Plug,
  Plus,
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
    { id: "approvals", label: "Approval Queue", icon: CheckSquare, badge: pendingCount },
    { id: "inbox", label: "All Mail", icon: Inbox },
    { id: "followups", label: "Follow-ups", icon: Clock, badge: dueFollowupsCount, warn: dueFollowupsCount > 0 },
    { id: "connector", label: "Mail Connector", icon: Plug },
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "logs", label: "Activity Log", icon: Activity },
    { id: "settings", label: "Settings", icon: Settings },
  ];

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-icon">
          <Mail size={17} />
        </div>
        <div>
          <h1>Mail Workspace</h1>
          <span>Inbox & Drafts</span>
        </div>
      </div>

      <button className="compose-btn" onClick={onOpenSimulate}>
        <Plus size={16} />
        Test Incoming Email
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
        <button className="connector-pill-btn" onClick={() => onSelectTab("connector")}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0 }}>
            <span className={`status-dot ${overview?.gmail_connected ? "on" : "off"}`} />
            <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              <strong style={{ color: "var(--text-strong)", display: "block" }}>
                {overview?.gmail_connected ? "Mailbox Connected" : "Connect Your Mail"}
              </strong>
              <span className="muted" style={{ fontSize: 11 }}>
                {overview?.gmail_connected ? overview.gmail_account : "Gmail / IMAP / OAuth2"}
              </span>
            </div>
          </div>
        </button>

        <div className="policy-box">
          <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 3 }}>
            <ShieldCheck size={14} />
            <strong>Manual Review Active</strong>
          </div>
          Engine: <strong>{(overview?.active_ai_provider || "gemini").toUpperCase()}</strong> • No auto-send
        </div>
      </div>
    </aside>
  );
}
