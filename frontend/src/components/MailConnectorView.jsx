import React, { useEffect, useState } from "react";
import { CheckCircle2, Copy, Link2, Mail, Plug, RefreshCw, Shield, Unlink } from "lucide-react";
import { api } from "../api";

export function MailConnectorView({ onConnectedChange, showToast }) {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  // IMAP / SMTP form state
  const [preset, setPreset] = useState("gmail_imap");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [imapHost, setImapHost] = useState("imap.gmail.com");
  const [imapPort, setImapPort] = useState("993");
  const [smtpHost, setSmtpHost] = useState("smtp.gmail.com");
  const [smtpPort, setSmtpPort] = useState("587");

  // Gmail OAuth client form state
  const [clientId, setClientId] = useState("");
  const [clientSecret, setClientSecret] = useState("");

  const loadStatus = async () => {
    setLoading(true);
    try {
      const data = await api.getConnectorStatus();
      setStatus(data);
      if (data.imap_smtp?.connected) {
        setEmail(data.imap_smtp.account_email || "");
        setPreset(data.imap_smtp.preset || "gmail_imap");
        setImapHost(data.imap_smtp.imap_host || "imap.gmail.com");
        setImapPort(String(data.imap_smtp.imap_port || 993));
        setSmtpHost(data.imap_smtp.smtp_host || "smtp.gmail.com");
        setSmtpPort(String(data.imap_smtp.smtp_port || 587));
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const handlePresetChange = (nextPreset) => {
    setPreset(nextPreset);
    const p = status?.presets?.[nextPreset];
    if (p) {
      setImapHost(p.imap_host);
      setImapPort(String(p.imap_port));
      setSmtpHost(p.smtp_host);
      setSmtpPort(String(p.smtp_port));
    }
  };

  const buildImapPayload = () => ({
    preset,
    email: email.trim(),
    password,
    imap_host: imapHost.trim(),
    imap_port: Number(imapPort || 993),
    smtp_host: smtpHost.trim(),
    smtp_port: Number(smtpPort || 587),
  });

  const handleTestImap = async () => {
    if (!email.trim() || !password) {
      showToast("Enter your email and App Password first.", true);
      return;
    }
    setBusy(true);
    try {
      const res = await api.testImapConnector(buildImapPayload());
      showToast(`Connection verified! Found ${res.inbox_messages} message(s) in INBOX.`);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  const handleConnectImap = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api.connectImapConnector(buildImapPayload());
      setPassword("");
      showToast(`Connected ${res.account_email} (${res.inbox_messages} messages in INBOX).`);
      await loadStatus();
      onConnectedChange();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  const handleSyncNow = async () => {
    setBusy(true);
    try {
      const res = await api.syncConnectedMail();
      showToast(`Synced ${res.new_emails} new email(s) via ${res.connector_type}.`);
      onConnectedChange();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  const handleDisconnect = async (type) => {
    setBusy(true);
    try {
      if (type === "gmail_oauth") {
        await api.disconnectGmail();
      } else {
        await api.disconnectImapConnector();
      }
      showToast("Mail connector disconnected.");
      await loadStatus();
      onConnectedChange();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  const handleSaveOAuthConfig = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.saveGmailOAuthConfig({ client_id: clientId, client_secret: clientSecret });
      setClientSecret("");
      showToast("Saved Google OAuth Client credentials. Now click Authorize Gmail.");
      await loadStatus();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  const handleStartGoogleOAuth = async () => {
    try {
      const { auth_url } = await api.getGmailAuthUrl();
      window.location.href = auth_url;
    } catch (err) {
      showToast(err.message, true);
    }
  };

  if (loading || !status) {
    return <div className="card">Loading mail connector status...</div>;
  }

  return (
    <>
      <div className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div className="avatar" style={{ width: 40, height: 40 }}>
            <Plug size={18} />
          </div>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <strong style={{ fontSize: 15, color: "var(--text-strong)" }}>
                {status.connected ? `Connected: ${status.account_email}` : "No Live Mail Account Connected"}
              </strong>
              <span className={`badge ${status.connected ? "badge-ok" : "prio-high"}`}>
                {status.connected ? status.active_type.replace("_", " ").toUpperCase() : "Simulation Mode"}
              </span>
            </div>
            <div className="muted" style={{ fontSize: 12.5 }}>
              {status.connected
                ? "Incoming mail syncs into your classifier & approval queue; approved replies send directly from your address."
                : "Connect Gmail, Outlook, or custom IMAP/SMTP below to read real inbox mail and send approved replies."}
            </div>
          </div>
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className="btn btn-primary btn-sm" onClick={handleSyncNow} disabled={!status.connected || busy}>
            <RefreshCw size={14} /> Sync Inbox Now
          </button>
          {status.connected && (
            <button
              className="btn btn-danger btn-sm"
              onClick={() => handleDisconnect(status.active_type)}
              disabled={busy}
            >
              <Unlink size={14} /> Disconnect
            </button>
          )}
        </div>
      </div>

      <div className="grid-2">
        <form className="card" onSubmit={handleConnectImap} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="card-header" style={{ marginBottom: 0 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Mail size={16} />
              <h3 className="card-title">Direct Mail Connector (IMAP / SMTP)</h3>
            </div>
            {status.imap_smtp?.connected && (
              <span className="badge badge-ok">
                <CheckCircle2 size={12} /> Active
              </span>
            )}
          </div>
          <p className="muted" style={{ margin: 0, fontSize: 12.5 }}>
            Fastest way to connect Gmail (with a 16-char Google App Password), Outlook, Yahoo, or a custom domain mailbox.
          </p>

          <div className="form-field">
            <label>Email Provider</label>
            <select className="select" value={preset} onChange={(e) => handlePresetChange(e.target.value)}>
              <option value="gmail_imap">Gmail (App Password)</option>
              <option value="outlook_imap">Outlook / Microsoft 365</option>
              <option value="yahoo_imap">Yahoo Mail</option>
              <option value="custom_imap">Custom IMAP / SMTP Server</option>
            </select>
          </div>

          <div className="grid-2">
            <div className="form-field">
              <label>Email Address</label>
              <input
                className="input"
                type="email"
                required
                placeholder="you@gmail.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="form-field">
              <label>App Password</label>
              <input
                className="input"
                type="password"
                required
                placeholder="xxxx xxxx xxxx xxxx"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
          </div>

          <div className="grid-2">
            <div className="form-field">
              <label>IMAP Server & Port</label>
              <div style={{ display: "flex", gap: 6 }}>
                <input
                  className="input"
                  style={{ flex: 1 }}
                  value={imapHost}
                  onChange={(e) => setImapHost(e.target.value)}
                  disabled={preset !== "custom_imap"}
                />
                <input
                  className="input"
                  style={{ width: 72 }}
                  value={imapPort}
                  onChange={(e) => setImapPort(e.target.value)}
                  disabled={preset !== "custom_imap"}
                />
              </div>
            </div>
            <div className="form-field">
              <label>SMTP Server & Port</label>
              <div style={{ display: "flex", gap: 6 }}>
                <input
                  className="input"
                  style={{ flex: 1 }}
                  value={smtpHost}
                  onChange={(e) => setSmtpHost(e.target.value)}
                  disabled={preset !== "custom_imap"}
                />
                <input
                  className="input"
                  style={{ width: 72 }}
                  value={smtpPort}
                  onChange={(e) => setSmtpPort(e.target.value)}
                  disabled={preset !== "custom_imap"}
                />
              </div>
            </div>
          </div>

          <div style={{ background: "var(--bg-subtle)", borderRadius: 8, padding: "9px 11px", fontSize: 12, color: "var(--text-muted)" }}>
            <strong>For Gmail:</strong> Enable 2-Step Verification in your Google Account, open{" "}
            <em>Security → App passwords</em>, generate a Mail password, and paste it above.
          </div>

          <div style={{ display: "flex", gap: 8, justifyContent: "flex-end", marginTop: 4 }}>
            <button type="button" className="btn btn-sm" onClick={handleTestImap} disabled={busy}>
              Test Connection
            </button>
            <button type="submit" className="btn btn-primary btn-sm" disabled={busy}>
              <Plug size={14} /> Connect Mailbox
            </button>
          </div>
        </form>

        <div className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="card-header" style={{ marginBottom: 0 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Shield size={16} />
              <h3 className="card-title">Gmail OAuth2 (Google Cloud API)</h3>
            </div>
            {status.gmail_oauth?.connected && (
              <span className="badge badge-ok">
                <CheckCircle2 size={12} /> Authorized
              </span>
            )}
          </div>
          <p className="muted" style={{ margin: 0, fontSize: 12.5 }}>
            Prefer OAuth2 without storing a password? Configure your Google Cloud OAuth Web Client here and authorize with Google.
          </p>

          <div className="form-field">
            <label>Authorized Redirect URI (Add in Google Cloud Console)</label>
            <div style={{ display: "flex", gap: 6 }}>
              <input className="input mono" style={{ flex: 1 }} readOnly value={status.gmail_oauth.redirect_uri} />
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => {
                  navigator.clipboard?.writeText(status.gmail_oauth.redirect_uri);
                  showToast("Redirect URI copied.");
                }}
              >
                <Copy size={13} /> Copy
              </button>
            </div>
          </div>

          <form onSubmit={handleSaveOAuthConfig} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div className="form-field">
              <label>
                Google Client ID{" "}
                {status.gmail_oauth.client_id_preview && (
                  <span className="mono">({status.gmail_oauth.client_id_preview})</span>
                )}
              </label>
              <input
                className="input"
                placeholder="xxxxxx.apps.googleusercontent.com"
                value={clientId}
                onChange={(e) => setClientId(e.target.value)}
                required
              />
            </div>
            <div className="form-field">
              <label>Google Client Secret</label>
              <input
                className="input"
                type="password"
                placeholder="GOCSPX-..."
                value={clientSecret}
                onChange={(e) => setClientSecret(e.target.value)}
                required
              />
            </div>
            <div style={{ display: "flex", gap: 8, justifyContent: "flex-end", flexWrap: "wrap" }}>
              <button type="submit" className="btn btn-sm" disabled={busy}>
                Save OAuth Client
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={handleStartGoogleOAuth}
                disabled={!status.gmail_oauth.oauth_configured || busy}
              >
                <Link2 size={14} /> Authorize Gmail
              </button>
            </div>
          </form>

          <div style={{ borderTop: "1px solid var(--border)", paddingTop: 10, fontSize: 12 }}>
            <strong>n8n Webhook Bridge</strong>
            <div className="mono muted" style={{ marginTop: 4 }}>
              POST http://localhost:8000/api/n8n/process-email
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
