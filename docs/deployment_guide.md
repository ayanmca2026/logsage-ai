# LogSage AI — Production Deployment Guide

Target architecture:
- **Database**: Managed PostgreSQL (Render PostgreSQL or compatible)
- **Backend**: Render Web Service (Docker runtime using `backend/Dockerfile`)
- **Frontend**: Vercel (React 19 + Vite static SPA in `frontend/`)

---

## 1. Environment Variable Reference

### Backend Variables (Render Web Service)

| Variable | Required | Example Placeholder | Purpose |
| :--- | :--- | :--- | :--- |
| `ENVIRONMENT` (or `APP_ENV`) | Yes | `production` | Enforces strict `SECRET_KEY` and CORS checks; disables auto `create_all` |
| `SECRET_KEY` | Yes | *(32+ random bytes)* | Signs/verifies HS256 JWT tokens (`generateValue: true` in `render.yaml`) |
| `DATABASE_URL` | Yes | `postgresql+psycopg2://user:pass@host:5432/db?sslmode=require` | Managed PostgreSQL DSN (`postgres://` auto-normalized to `postgresql+psycopg2://`) |
| `CORS_ORIGINS` | Yes | `https://your-app.vercel.app` | Comma-separated allowed frontend origins (no `*` in production) |
| `STORAGE_DIR` | Recommended | `/var/data/logsage` | Base directory on Render Persistent Disk for `uploads/`, `reports/`, `faiss_index/` |
| `MAX_UPLOAD_SIZE_MB` | No | `25` | Max upload payload size in MB |
| `ML_MODEL_PATH` | No | `ml/models/isolation_forest.joblib` | Trained Isolation Forest model artifact |
| `ML_SCALER_PATH` | No | `ml/models/scaler.joblib` | Fitted StandardScaler artifact |
| `ML_METADATA_PATH` | No | `ml/models/model_metadata.json` | Calibrated threshold and feature metadata |
| `KNOWLEDGE_BASE_DIR` | No | `backend/knowledge_base` | Troubleshooting markdown runbooks |
| `EMBEDDING_MODEL_NAME` | No | `sentence-transformers/all-MiniLM-L6-v2` | Embedding backend (`hash` available for ultra-low-memory fallback) |
| `LLM_PROVIDER` | No | `disabled` | `disabled` \| `openai` \| `openai_compatible` \| `gemini` |
| `LLM_API_KEY` | If LLM enabled | *(secret key in Render env)* | API key for configured LLM provider |
| `LLM_MODEL` | No | `gpt-4o-mini` | Model identifier for LLM provider |
| `LLM_BASE_URL` | Optional | `https://api.openai.com/v1` | Custom OpenAI-compatible base URL |

### Frontend Variables (Vercel Project)

| Variable | Required | Example Placeholder | Purpose |
| :--- | :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Yes | `https://<your-render-backend>.onrender.com/api/v1` | Full backend API v1 base URL |

> **Security Rule**: Never place `SECRET_KEY`, `DATABASE_URL`, or `LLM_API_KEY` inside Vercel or any `VITE_*` variable.

---

## 2. Step 1 — Managed PostgreSQL Setup

1. Create a managed PostgreSQL database (Render PostgreSQL or compatible provider).
2. Copy the **External/Internal Connection String**.
3. Ensure SSL is enabled for external connections (`?sslmode=require`).
4. Note backup/snapshot settings in your PostgreSQL provider dashboard.

---

## 3. Step 2 — Backend Deployment on Render

You can deploy via [`render.yaml`](../render.yaml) (Render Blueprint) or manually as a Docker Web Service:

1. Connect your GitHub repository to Render.
2. Configure the Web Service:
   - **Runtime**: `Docker`
   - **Dockerfile Path**: `./backend/Dockerfile`
   - **Docker Context**: `.` (repository root, required so both `backend/` and `ml/` are copied)
   - **Instance Plan**: `Standard` (2 GB RAM recommended because `sentence-transformers` + `torch` + `faiss-cpu` exceed 512 MB Free RAM)
   - **Health Check Path**: `/health` (and `/ready` verifies live DB connectivity)
3. Mount a **Persistent Disk**:
   - **Mount Path**: `/var/data/logsage`
   - Set `STORAGE_DIR=/var/data/logsage` so uploaded log files, generated PDFs, and the FAISS index survive container restarts.
4. Set required secrets (`SECRET_KEY`, `DATABASE_URL`, `CORS_ORIGINS`, optional `LLM_API_KEY`) in Render's Environment tab.
5. On startup, `backend/Dockerfile` executes:
   ```sh
   alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
   ```
6. Verify deployment:
   - `GET https://<backend-host>/health` → `{"status": "healthy", "ml_model_ready": true, ...}`
   - `GET https://<backend-host>/ready` → `{"status": "ready", "database": "connected", ...}`
   - `GET https://<backend-host>/docs` → Swagger UI loads

---

## 4. Step 3 — Frontend Deployment on Vercel

1. Import the GitHub repository in Vercel.
2. Configure Project Settings:
   - **Root Directory**: `frontend`
   - **Framework Preset**: `Vite`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
3. Add Environment Variable:
   - `VITE_API_BASE_URL=https://<your-render-backend>.onrender.com/api/v1`
4. Ensure [`frontend/vercel.json`](../frontend/vercel.json) is committed so SPA refreshes on `/dashboard`, `/logs`, `/incidents`, `/reports` rewrite cleanly to `/index.html`.
5. Deploy and copy your assigned `https://<your-app>.vercel.app` URL.

---

## 5. Step 4 — Configure CORS Allowlist

1. Go to Render → Backend Service → **Environment**.
2. Set `CORS_ORIGINS` to your exact Vercel URL(s), comma-separated (e.g., `https://logsage-ai.vercel.app`).
3. Never use `*` in production. Trigger a backend redeploy or restart if needed.

---

## 6. Step 5 — Production Smoke Test Checklist

After deploying both services, verify end-to-end against live URLs:
1. Open the Vercel frontend URL and register a new user.
2. Refresh the browser directly on `/dashboard`, `/upload`, `/logs`, `/anomalies`, `/incidents`, and `/reports` (verifies `vercel.json` SPA routing).
3. Upload `datasets/samples/sample_application.log`, `sample_errors.csv`, and `sample_system_logs.json`.
4. Confirm parsed counts, Log Explorer pagination/filtering, and Isolation Forest anomaly scores.
5. Open an incident, click **Generate AI Explanation**, verify RAG citations and mode (`llm` or `rule_based_fallback`), change status, and download the PDF report.
6. Register a second user in an incognito window and confirm cross-user resource isolation.

---

## 7. Troubleshooting

- **CORS errors in browser**: Confirm `CORS_ORIGINS` on Render matches the exact `https://...` Vercel origin without trailing slashes.
- **502 / Out-of-Memory on Render**: Upgrade from Free (512 MB) to Standard (2 GB) if using `sentence-transformers/all-MiniLM-L6-v2`, or set `EMBEDDING_MODEL_NAME=hash` for minimal memory usage.
- **Reports disappear after redeploy**: Confirm a Render Persistent Disk is mounted at `/var/data/logsage` and `STORAGE_DIR=/var/data/logsage` is set.
- **404 on page refresh in Vercel**: Verify `frontend/vercel.json` is inside the `frontend` root directory.
