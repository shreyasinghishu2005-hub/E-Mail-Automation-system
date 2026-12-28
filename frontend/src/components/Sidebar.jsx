import React from "react";
import {
  Activity,
  CheckSquare,
  Clock,
  Inbox,
  LayoutDashboard,
  Mail,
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
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "approvals", label: "Approval Queue", icon: CheckSquare, badge: pendingCount },
    { id: "inbox", label: "All Mail", icon: Inbox },
    {
      id: "followups",
      label: "Follow-ups",
      icon: Clock,
      badge: dueFollowupsCount,
      warn: dueFollowupsCount > 0,
    },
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
        <div className="policy-box">
          <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 4 }}>
            <ShieldCheck size={14} />
            <strong>Manual Review Active</strong>
          </div>
          Drafts wait for your approval before sending.
        </div>
        {overview && (
          <div style={{ fontSize: 12, color: "var(--text-muted)", padding: "0 4px" }}>
            <div>
              Draft Engine: <strong>{overview.active_ai_provider.toUpperCase()}</strong>
            </div>
            <div>
              Account:{" "}
              <strong>
                {overview.gmail_connected ? overview.gmail_account || "Connected" : "Local Simulation"}
              </strong>
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
