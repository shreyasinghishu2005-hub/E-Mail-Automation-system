import React, { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api } from "../api";
import { formatRelativeTime } from "../utils";

export function LogsView({ showToast }) {
  const [logs, setLogs] = useState([]);
  const [moduleFilter, setModuleFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const loadLogs = async () => {
    setLoading(true);
    try {
      const data = await api.getLogs({ module: moduleFilter, status: statusFilter, limit: 150 });
      setLogs(data);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLogs();
  }, [moduleFilter, statusFilter]);

  return (
    <>
      <div className="filters-bar">
        <select className="select" value={moduleFilter} onChange={(e) => setModuleFilter(e.target.value)}>
          <option value="">All Modules</option>
          <option value="email_reader">Email Reader</option>
          <option value="email_classifier">Email Classifier</option>
          <option value="priority_manager">Priority Manager</option>
          <option value="ai_response_generator">Reply Generator</option>
          <option value="email_sender">Email Sender</option>
          <option value="followup_manager">Follow-up Manager</option>
          <option value="n8n_webhook">n8n Webhook</option>
          <option value="system">System</option>
        </select>

        <select className="select" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="success">Success</option>
          <option value="error">Error</option>
          <option value="warning">Warning</option>
        </select>

        <button className="btn btn-sm" onClick={loadLogs}>
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      <div className="card" style={{ padding: 0, overflow: "hidden" }}>
        {loading ? (
          <div style={{ padding: 18 }}>Loading activity logs...</div>
        ) : logs.length === 0 ? (
          <div className="muted" style={{ padding: 18 }}>
            No logs match the current filter.
          </div>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Module</th>
                  <th>Action</th>
                  <th>Status</th>
                  <th>Message</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td className="muted">{formatRelativeTime(log.created_at)}</td>
                    <td className="mono">{log.module}</td>
                    <td className="mono">{log.action}</td>
                    <td>
                      <span className={`badge ${log.status === "error" ? "prio-urgent" : "badge-ok"}`}>
                        {log.status}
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
