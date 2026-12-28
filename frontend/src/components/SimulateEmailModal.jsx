import React, { useState } from "react";
import { Send, X } from "lucide-react";
import { api } from "../api";

export function SimulateEmailModal({ activeProvider, onClose, onCreated, showToast }) {
  const [preset, setPreset] = useState("sponsorship");
  const [aiProvider, setAiProvider] = useState(activeProvider || "gemini");
  const [useCustom, setUseCustom] = useState(false);
  const [senderName, setSenderName] = useState("");
  const [senderEmail, setSenderEmail] = useState("");
  const [subject, setSubject] = useState("");
  const [bodyText, setBodyText] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const payload = useCustom
        ? {
            sender_name: senderName || "Test Sender",
            sender_email: senderEmail || "sender@example.com",
            subject: subject || "Inquiry",
            body_text: bodyText || "Hello, reaching out regarding collaboration.",
            ai_provider: aiProvider,
          }
        : {
            preset,
            ai_provider: aiProvider,
          };

      const email = await api.simulateEmail(payload);
      showToast(`Processed "${email.subject}" -> ${email.category} (${email.priority.toUpperCase()}).`);
      onCreated(email);
      onClose();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={handleSubmit}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h3 style={{ margin: 0 }}>Simulate Incoming Email Pipeline</h3>
          <button type="button" className="btn btn-sm" onClick={onClose}>
            <X size={14} />
          </button>
        </div>
        <p className="muted" style={{ margin: 0, fontSize: 13 }}>
          Runs Step 1 (Ingest) → Step 2 (Classify & Priority) → Step 3 (AI Draft) → Step 4B (Manual Approval Queue).
        </p>

        <div className="grid-2">
          <div className="form-field">
            <label>Email Scenario</label>
            <select
              className="select"
              value={useCustom ? "custom" : preset}
              onChange={(e) => {
                if (e.target.value === "custom") {
                  setUseCustom(true);
                } else {
                  setUseCustom(false);
                  setPreset(e.target.value);
                }
              }}
            >
              <option value="sponsorship">Business / Gold Sponsorship Inquiry</option>
              <option value="hackers_unity">Hacker's Unity Chapter & Mentors</option>
              <option value="urgent_speaker">Urgent Speaker Travel & Deadline</option>
              <option value="personal">Personal Weekend Catch-up</option>
              <option value="newsletter">Newsletter Digest (No Reply Needed)</option>
              <option value="custom">Custom Email Content...</option>
            </select>
          </div>

          <div className="form-field">
            <label>AI Draft Engine</label>
            <select className="select" value={aiProvider} onChange={(e) => setAiProvider(e.target.value)}>
              <option value="gemini">Google Gemini</option>
              <option value="openai">OpenAI</option>
            </select>
          </div>
        </div>

        {useCustom && (
          <>
            <div className="grid-2">
              <div className="form-field">
                <label>Sender Name</label>
                <input className="input" value={senderName} onChange={(e) => setSenderName(e.target.value)} />
              </div>
              <div className="form-field">
                <label>Sender Email</label>
                <input
                  className="input"
                  type="email"
                  required
                  value={senderEmail}
                  onChange={(e) => setSenderEmail(e.target.value)}
                />
              </div>
            </div>
            <div className="form-field">
              <label>Subject</label>
              <input className="input" required value={subject} onChange={(e) => setSubject(e.target.value)} />
            </div>
            <div className="form-field">
              <label>Body</label>
              <textarea
                className="textarea"
                rows={4}
                required
                value={bodyText}
                onChange={(e) => setBodyText(e.target.value)}
              />
            </div>
          </>
        )}

        <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
          <button type="button" className="btn" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            <Send size={14} /> {busy ? "Processing..." : "Run Pipeline"}
          </button>
        </div>
      </form>
    </div>
  );
}
