# Google Cloud Deployment Guide (Cloud Run + Cloud SQL PostgreSQL)

## 1. Provision Cloud SQL (PostgreSQL 16)
```bash
gcloud sql instances create mail-automation-pg \
  --database-version=POSTGRES_16 \
  --tier=db-f1-micro \
  --region=asia-south1

gcloud sql databases create mail_automation --instance=mail-automation-pg
gcloud sql users create mail_user --instance=mail-automation-pg --password="STRONG_PASSWORD"
```

Optionally initialize indexes and tables manually with `deploy/schema.sql` (SQLAlchemy also runs `create_all` on startup).

## 2. Store Secrets in Secret Manager
Store:
- `GEMINI_API_KEY`
- `OPENAI_API_KEY`
- `GMAIL_CLIENT_ID`
- `GMAIL_CLIENT_SECRET`
- `N8N_WEBHOOK_SECRET`
- `DATABASE_URL` (`postgresql+psycopg://mail_user:STRONG_PASSWORD@/mail_automation?host=/cloudsql/PROJECT_ID:asia-south1:mail-automation-pg`)

## 3. Deploy with Cloud Build & Cloud Run
1. Update the Google Cloud OAuth2 Authorized Redirect URI to `https://<your-backend-url>/api/gmail/callback`.
2. Create an Artifact Registry repository (`mail-automation`).
3. Run:
```bash
gcloud builds submit --config deploy/cloudbuild.yaml \
  --substitutions=_CLOUDSQL_CONNECTION="PROJECT_ID:asia-south1:mail-automation-pg",_BACKEND_PUBLIC_URL="https://YOUR_BACKEND_URL"
```

## 4. Connect n8n
Host n8n on Cloud Run or n8n Cloud, import the JSON files from `n8n/`, and point `MAIL_API_BASE_URL` to your Cloud Run backend URL.
