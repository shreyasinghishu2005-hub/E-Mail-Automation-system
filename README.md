# Mail Automation System (All-in-One)

An end-to-end **Mail Automation System** supporting **Personal**, **Hacker's Unity**, and **Business / Sponsorship** emails with **configurable Google Gemini & OpenAI drafting**, **mandatory human approval before sending**, **Gmail API OAuth2**, **PostgreSQL**, **n8n workflows**, and a **React Analytics & Approval Dashboard**.

---

## Architecture Pipeline

1. **Email Input (`Email Reader`)**: Gmail API inbox sync or n8n Gmail Trigger webhook (`/api/n8n/process-email`), plus built-in simulation presets for local testing.
2. **Email Classification & Priority (`Email Classifier` + `Priority Manager`)**: Categorizes into `business_sponsorship`, `hackers_unity`, `personal`, `newsletter_noise`, or `other`; assigns intent, confidence score, urgency (`urgent`, `high`, `normal`, `low`), and escalation reasons.
3. **AI Processing Engine (`AI Response Generator`)**: Generates context-aware reply drafts using **Google Gemini** or **OpenAI** (switchable in Settings or per draft) with category-specific personas.
4. **4B. Mandatory Manual Approval Queue (`Email Sender`)**: Every reply is staged as `pending_approval`. Humans review, edit, regenerate with custom instructions, save as a Gmail Draft, reject/archive, or **Approve & Send**. Zero emails are sent without explicit approval.
5. **Tracking, Follow-ups & Reporting (`Follow-up Manager` + `Tracking & Reporting`)**: Schedules follow-up reminders, generates AI follow-up nudges, records full audit logs (`automation_logs`), and exposes metrics on the React dashboard.

---

## Core Modules

| Module | File | Responsibility |
| --- | --- | --- |
| Email Reader | `backend/app/modules/email_reader.py` | Gmail OAuth2 client, MIME parser, inbox sync, simulation presets |
| Email Classifier | `backend/app/modules/email_classifier.py` | LLM + heuristic classification across all categories & intents |
| Priority Manager | `backend/app/modules/priority_manager.py` | Urgency scoring (`0-100`), VIP matching, rule escalation |
| AI Response Generator | `backend/app/modules/ai_response_generator.py` | Gemini & OpenAI reply drafting, regeneration, follow-up nudges |
| Follow-up Manager | `backend/app/modules/followup_manager.py` | Follow-up scheduling, due checks, snoozing, completion |
| Email Sender | `backend/app/modules/email_sender.py` | Strict approval gate, Gmail Drafts & Send API + simulation mode |
| Pipeline & Reporting | `backend/app/modules/pipeline.py`, `reporting.py` | End-to-end orchestration, analytics aggregation, audit logs |
| Dashboard | `frontend/src/` | React + Vite console for Overview, Approval Queue, Inbox, Follow-ups, Logs & Settings |

---

## Quick Start (Local Development)

### 1. Configure Environment
Copy `.env.example` to `.env` in `mail-automation-system/` and add your `GEMINI_API_KEY`, `OPENAI_API_KEY`, and optionally Gmail OAuth credentials. Local SQLite works out of the box if PostgreSQL isn't running locally (`DATABASE_URL` in `.env.example`), and `deploy/schema.sql` + `docker-compose.yml` provide full PostgreSQL 16 setup.

### 2. Run FastAPI Backend
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
API docs: `http://localhost:8000/docs`

### 3. Run React Frontend
```powershell
cd frontend
npm run dev
```
Dashboard: `http://localhost:5173`

### 4. Run Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### 5. Full Stack via Docker Compose (PostgreSQL + Backend + Frontend + n8n)
```powershell
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`
- n8n: `http://localhost:5678` (see `n8n/README.md` to import the 3 workflows)
