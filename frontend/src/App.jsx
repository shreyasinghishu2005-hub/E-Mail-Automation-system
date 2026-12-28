import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api } from "./api";
import { ApprovalQueueView } from "./components/ApprovalQueueView";
import { DashboardView } from "./components/DashboardView";
import { FollowupsView } from "./components/FollowupsView";
import { InboxView } from "./components/InboxView";
import { LogsView } from "./components/LogsView";
import { SettingsView } from "./components/SettingsView";
import { Sidebar } from "./components/Sidebar";
import { SimulateEmailModal } from "./components/SimulateEmailModal";

const TAB_TITLES = {
  overview: ["Overview & Analytics", "End-to-end metrics across Personal, Hacker's Unity & Sponsorship mail"],
  approvals: ["Manual Approval Queue", "Review, edit, regenerate, and approve every AI reply before sending"],
  inbox: ["Inbox & Triage Explorer", "Inspect incoming emails, AI classification confidence, and overrides"],
  followups: ["Follow-up Manager", "Track due reminders and generate AI check-in nudges"],
  logs: ["Execution & Audit Logs", "Step-by-step trace of Email Reader, Classifier, AI Engine, and Sender"],
  settings: ["Settings, Personas & Rules", "Switch between Gemini & OpenAI, manage rules, and connect Gmail OAuth2"],
};

export default function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [overview, setOverview] = useState(null);
  const [recentLogs, setRecentLogs] = useState([]);
  const [showSimulate, setShowSimulate] = useState(false);
  const [toast, setToast] = useState(null);

  const showToast = useCallback((message, isError = false) => {
    setToast({ message, isError });
    window.setTimeout(() => setToast(null), 4000);
  }, []);

  const refreshOverview = useCallback(async () => {
    try {
      const [ov, lg] = await Promise.all([api.getOverview(), api.getLogs({ limit: 15 })]);
      setOverview(ov);
      setRecentLogs(lg);
    } catch (err) {
      showToast(err.message, true);
    }
  }, [showToast]);

  useEffect(() => {
    refreshOverview();
    const params = new URLSearchParams(window.location.search);
    if (params.get("gmail_connected") === "true") {
      showToast("Gmail OAuth connected successfully!");
      window.history.replaceState({}, "", window.location.pathname);
    } else if (params.get("gmail_error")) {
      showToast(`Gmail OAuth error: ${params.get("gmail_error")}`, true);
      window.history.replaceState({}, "", window.location.pathname);
    }
  }, [refreshOverview, showToast]);

  const [title, subtitle] = TAB_TITLES[activeTab] || TAB_TITLES.overview;
  const activeProvider = overview?.active_ai_provider || "gemini";

  return (
    <div className="app-shell">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        pendingCount={overview?.pending_approval_count || 0}
        dueFollowupsCount={overview?.due_followups_count || 0}
        overview={overview}
        onOpenSimulate={() => setShowSimulate(true)}
      />

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-title">
            <h2>{title}</h2>
            <p>{subtitle}</p>
          </div>
          <div className="topbar-actions">
            {overview?.gmail_connected && (
              <button
                className="btn btn-sm"
                onClick={async () => {
                  try {
                    const res = await api.syncGmail();
                    showToast(`Synced ${res.new_emails} new Gmail email(s).`);
                    refreshOverview();
                  } catch (err) {
                    showToast(err.message, true);
                  }
                }}
              >
                <RefreshCw size={14} /> Sync Gmail
              </button>
            )}
            <button className="btn btn-sm" onClick={refreshOverview}>
              <RefreshCw size={14} /> Refresh Metrics
            </button>
          </div>
        </header>

        <div className="content">
          {activeTab === "overview" && (
            <DashboardView
              overview={overview}
              logs={recentLogs}
              onNavigate={setActiveTab}
            />
          )}

          {activeTab === "approvals" && (
            <ApprovalQueueView
              activeProvider={activeProvider}
              onActionDone={refreshOverview}
              showToast={showToast}
            />
          )}

          {activeTab === "inbox" && (
            <InboxView
              activeProvider={activeProvider}
              onActionDone={refreshOverview}
              showToast={showToast}
              onOpenApprovals={() => setActiveTab("approvals")}
            />
          )}

          {activeTab === "followups" && (
            <FollowupsView
              activeProvider={activeProvider}
              onActionDone={refreshOverview}
              showToast={showToast}
            />
          )}

          {activeTab === "logs" && <LogsView showToast={showToast} />}

          {activeTab === "settings" && (
            <SettingsView onUpdated={refreshOverview} showToast={showToast} />
          )}
        </div>
      </main>

      {showSimulate && (
        <SimulateEmailModal
          activeProvider={activeProvider}
          onClose={() => setShowSimulate(false)}
          onCreated={(email) => {
            refreshOverview();
            if (email.requires_reply) {
              setActiveTab("approvals");
            }
          }}
          showToast={showToast}
        />
      )}

      {toast && <div className={`toast ${toast.isError ? "error" : ""}`}>{toast.message}</div>}
    </div>
  );
}
