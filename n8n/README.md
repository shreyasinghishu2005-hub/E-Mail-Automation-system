# n8n Workflows — Mail Automation System

This folder keeps your original uploaded workflow and adds three production workflows connected to the FastAPI backend:

| File | Purpose |
| --- | --- |
| `original-chat-workflow.json` | Your original `My workflow.json` preserved as reference |
| `mail-automation-main-workflow.json` | **Gmail Trigger** -> FastAPI classification/priority/AI draft -> saves **Gmail Draft** for manual review (never auto-sends) |
| `chat-assistant-upgraded-workflow.json` | Upgrades your Gemini Chat Agent with tools to inspect `/api/n8n/pending-approvals` and approve drafts only after chat confirmation |
| `followup-scheduler-workflow.json` | Polls `/api/followups/due` every 4 hours and pre-generates follow-up reminder drafts |

## Import & Configuration Steps

1. In n8n, open **Workflows → Import from File** and import the JSON workflows you want.
2. Re-attach your **Gmail OAuth2** and **Google Gemini (PaLM) API** credentials on the Gmail and Gemini nodes.
3. Set these n8n environment variables (or replace the fallback values in the HTTP nodes):
   - `MAIL_API_BASE_URL` (e.g., `http://backend:8000` in Docker Compose, or `http://host.docker.internal:8000` when n8n runs in Docker and FastAPI runs locally)
   - `N8N_WEBHOOK_SECRET` (must match `N8N_WEBHOOK_SECRET` in `.env`)
4. Toggle each imported workflow **Active**.
