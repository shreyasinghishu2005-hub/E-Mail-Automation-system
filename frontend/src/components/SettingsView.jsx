import React, { useEffect, useState } from "react";
import { Link2, Plus, RefreshCw, Save, Trash2 } from "lucide-react";
import { api } from "../api";
import { formatCategory } from "../utils";

export function SettingsView({ onUpdated, showToast }) {
  const [cfg, setCfg] = useState(null);
  const [gmail, setGmail] = useState(null);
  const [provider, setProvider] = useState("gemini");
  const [geminiModel, setGeminiModel] = useState("gemini-2.5-flash");
  const [openaiModel, setOpenaiModel] = useState("gpt-4o-mini");
  const [personas, setPersonas] = useState({});
  const [vipText, setVipText] = useState("");
  const [saving, setSaving] = useState(false);

  const [ruleName, setRuleName] = useState("");
  const [ruleCategory, setRuleCategory] = useState("business_sponsorship");
  const [ruleKeywords, setRuleKeywords] = useState("");
  const [rulePriority, setRulePriority] = useState("high");
  const [ruleFollowupHours, setRuleFollowupHours] = useState("48");
  const [ruleInstruction, setRuleInstruction] = useState("");

  const load = async () => {
    try {
      const [sData, gData] = await Promise.all([api.getSettings(), api.getGmailStatus()]);
      setCfg(sData);
      setGmail(gData);
      setProvider(sData.default_ai_provider);
      setGeminiModel(sData.gemini_model);
      setOpenaiModel(sData.openai_model);
      setPersonas(sData.category_personas || {});
      setVipText((sData.vip_domains_and_senders || []).join(", "));
    } catch (err) {
      showToast(err.message, true);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSaveSettings = async () => {
    setSaving(true);
    try {
      await api.updateSettings({
        default_ai_provider: provider,
        gemini_model: geminiModel,
        openai_model: openaiModel,
        category_personas: personas,
        vip_domains_and_senders: vipText
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean),
      });
      await load();
      onUpdated();
      showToast("AI & automation settings saved.");
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setSaving(false);
    }
  };

  const handleConnectGmail = async () => {
    try {
      const { auth_url } = await api.getGmailAuthUrl();
      window.location.href = auth_url;
    } catch (err) {
      showToast(err.message, true);
    }
  };

  const handleSyncGmail = async () => {
    try {
      const res = await api.syncGmail();
      showToast(`Synced ${res.new_emails} new email(s) from Gmail (${res.skipped_duplicates} already ingested).`);
      onUpdated();
    } catch (err) {
      showToast(err.message, true);
    }
  };

  const handleCreateRule = async (e) => {
    e.preventDefault();
    if (!ruleName.trim()) return;
    try {
      await api.createRule({
        name: ruleName.trim(),
        category: ruleCategory,
        match_subject_keywords: ruleKeywords
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        target_priority: rulePriority,
        requires_manual_approval: true,
        auto_schedule_followup_hours: ruleFollowupHours ? Number(ruleFollowupHours) : null,
        custom_reply_instruction: ruleInstruction.trim() || null,
      });
      setRuleName("");
      setRuleKeywords("");
      setRuleInstruction("");
      await load();
      showToast("Automation rule created.");
    } catch (err) {
      showToast(err.message, true);
    }
  };

  if (!cfg) return <div className="card">Loading settings...</div>;

  return (
    <>
      <div className="grid-2">
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <h3 className="card-title">AI Engine Configuration (Gemini & OpenAI)</h3>
          <div className="form-field">
            <label>Default AI Provider</label>
            <select className="select" value={provider} onChange={(e) => setProvider(e.target.value)}>
              <option value="gemini">
                Google Gemini ({cfg.providers_configured.gemini ? "API Key Configured" : "Key Missing in .env"})
              </option>
              <option value="openai">
                OpenAI ({cfg.providers_configured.openai ? "API Key Configured" : "Key Missing in .env"})
              </option>
            </select>
          </div>
          <div className="grid-2">
            <div className="form-field">
              <label>Gemini Model</label>
              <input className="input" value={geminiModel} onChange={(e) => setGeminiModel(e.target.value)} />
            </div>
            <div className="form-field">
              <label>OpenAI Model</label>
              <input className="input" value={openaiModel} onChange={(e) => setOpenaiModel(e.target.value)} />
            </div>
          </div>
          <div className="form-field">
            <label>VIP Senders / Domains (comma-separated)</label>
            <input className="input" value={vipText} onChange={(e) => setVipText(e.target.value)} />
          </div>
          <div style={{ fontSize: 12, color: "#6ee7b7" }}>
            Automation Policy: <strong>AI Drafts + Manual Approval for All Emails</strong> (no unapproved sends).
          </div>
        </div>

        <div className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <h3 className="card-title">Gmail OAuth2 & n8n Integration</h3>
          {gmail && (
            <>
              <div style={{ fontSize: 13 }}>
                Status:{" "}
                <span className={`badge ${gmail.connected ? "cat-personal" : "cat-business_sponsorship"}`}>
                  {gmail.connected ? `Connected: ${gmail.account_email}` : "Not Connected (Simulation Ready)"}
                </span>
              </div>
              <div className="muted" style={{ fontSize: 12 }}>
                OAuth Client Configured: <strong>{gmail.oauth_configured ? "Yes" : "No (Add GMAIL_CLIENT_ID & SECRET in .env)"}</strong>
                <br />
                Redirect URI: <span className="mono">{gmail.redirect_uri}</span>
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button className="btn btn-primary btn-sm" onClick={handleConnectGmail}>
                  <Link2 size={14} /> Connect Gmail OAuth
                </button>
                <button className="btn btn-sm" onClick={handleSyncGmail} disabled={!gmail.connected}>
                  <RefreshCw size={14} /> Sync Inbox Now
                </button>
                {gmail.connected && (
                  <button
                    className="btn btn-danger btn-sm"
                    onClick={async () => {
                      await api.disconnectGmail();
                      await load();
                      onUpdated();
                      showToast("Gmail disconnected.");
                    }}
                  >
                    Disconnect
                  </button>
                )}
              </div>
            </>
          )}

          <div style={{ borderTop: "1px solid var(--border)", paddingTop: 10, fontSize: 12 }}>
            <strong>n8n Webhook Endpoints</strong>
            <div className="mono muted" style={{ marginTop: 4 }}>
              POST /api/n8n/process-email (Header: X-N8N-Secret)
              <br />
              GET /api/n8n/pending-approvals
              <br />
              POST /api/n8n/drafts/{"{draft_id}"}/approve
            </div>
          </div>
        </div>
      </div>

      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <div className="card-header" style={{ marginBottom: 0 }}>
          <h3 className="card-title">Category Reply Personas</h3>
          <button className="btn btn-primary btn-sm" onClick={handleSaveSettings} disabled={saving}>
            <Save size={14} /> {saving ? "Saving..." : "Save All Settings"}
          </button>
        </div>
        <div className="grid-2">
          {["business_sponsorship", "hackers_unity", "personal", "other"].map((cat) => (
            <div key={cat} className="form-field">
              <label>{formatCategory(cat)}</label>
              <textarea
                className="textarea"
                rows={3}
                value={personas[cat] || ""}
                onChange={(e) => setPersonas({ ...personas, [cat]: e.target.value })}
              />
            </div>
          ))}
        </div>
      </div>

      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <h3 className="card-title">Priority & Drafting Rules</h3>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Rule</th>
                <th>Category</th>
                <th>Keywords</th>
                <th>Priority</th>
                <th>Guidance</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {cfg.rules.map((r) => (
                <tr key={r.id}>
                  <td style={{ fontWeight: 600 }}>{r.name}</td>
                  <td>
                    <span className={`badge cat-${r.category}`}>{formatCategory(r.category)}</span>
                  </td>
                  <td className="mono">{(r.match_subject_keywords || []).join(", ")}</td>
                  <td>{r.target_priority || "-"}</td>
                  <td className="muted">{r.custom_reply_instruction || "-"}</td>
                  <td>
                    <div style={{ display: "flex", gap: 6 }}>
                      <button
                        className="btn btn-sm"
                        onClick={async () => {
                          await api.toggleRule(r.id);
                          await load();
                        }}
                      >
                        {r.enabled ? "Enabled" : "Disabled"}
                      </button>
                      <button
                        className="btn btn-danger btn-sm"
                        onClick={async () => {
                          await api.deleteRule(r.id);
                          await load();
                        }}
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <form onSubmit={handleCreateRule} style={{ borderTop: "1px solid var(--border)", paddingTop: 12 }}>
          <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 10 }}>Add New Automation Rule</div>
          <div className="grid-2" style={{ marginBottom: 10 }}>
            <input
              className="input"
              placeholder="Rule name (e.g., VIP Sponsors)"
              value={ruleName}
              onChange={(e) => setRuleName(e.target.value)}
              required
            />
            <select className="select" value={ruleCategory} onChange={(e) => setRuleCategory(e.target.value)}>
              <option value="business_sponsorship">Business & Sponsorship</option>
              <option value="hackers_unity">Hacker's Unity</option>
              <option value="personal">Personal</option>
              <option value="other">Other</option>
            </select>
            <input
              className="input"
              placeholder="Subject keywords (comma-separated)"
              value={ruleKeywords}
              onChange={(e) => setRuleKeywords(e.target.value)}
            />
            <div style={{ display: "flex", gap: 8 }}>
              <select className="select" value={rulePriority} onChange={(e) => setRulePriority(e.target.value)}>
                <option value="urgent">Urgent</option>
                <option value="high">High</option>
                <option value="normal">Normal</option>
              </select>
              <input
                className="input"
                type="number"
                style={{ width: 120 }}
                placeholder="Follow-up hrs"
                value={ruleFollowupHours}
                onChange={(e) => setRuleFollowupHours(e.target.value)}
              />
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <input
              className="input"
              style={{ flex: 1 }}
              placeholder="Custom AI drafting instruction for this rule..."
              value={ruleInstruction}
              onChange={(e) => setRuleInstruction(e.target.value)}
            />
            <button type="submit" className="btn btn-primary btn-sm">
              <Plus size={14} /> Add Rule
            </button>
          </div>
        </form>
      </div>
    </>
  );
}
