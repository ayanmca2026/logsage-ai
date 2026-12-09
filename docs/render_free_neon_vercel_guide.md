# LogSage AI — $0/Month Free Deployment Guide (Render Free + Neon + Vercel + Gemini)

This configuration deploys the complete **LogSage AI** application at **$0/month (no credit card required)**:

- **Database:** Neon Serverless PostgreSQL (Free, never expires)
- **Backend:** Render Free Web Service (512 MB RAM, Docker using `backend/Dockerfile.lite` + `backend/requirements-lite.txt`)
- **Frontend:** Vercel Hobby Tier (Free)
- **LLM:** Google AI Studio Gemini Free Tier (`LLM_PROVIDER=gemini`, or `disabled` fallback)

> **Why `Dockerfile.lite`?** Render Free provides 512 MB RAM, which cannot fit PyTorch/`sentence-transformers`. `Dockerfile.lite` uses `requirements-lite.txt` and `EMBEDDING_MODEL_NAME=hash` with `faiss-cpu`, keeping full **Isolation Forest ML**, **Drain3**, **FAISS RAG**, **Gemini**, and **ReportLab PDF** under 512 MB RAM.

---

## Step 1: Push Latest Code to GitHub
```powershell
cd D:\MyProject\logsage-ai
git -c http.version=HTTP/1.1 -c http.postBuffer=524288000 push origin main
```

---

## Step 2: Neon PostgreSQL (Already Created)
- Copy your **non-pooled** `DATABASE_URL` (`postgresql://neondb_owner:...@ep-...aws.neon.tech/neondb?sslmode=require`).
- *(Avoid the `-pooler` URL because `alembic upgrade head` runs on startup.)*

---

## Step 3: Google AI Studio Gemini API Key
1. Open **https://aistudio.google.com/api-keys**.
2. Click **Create API key** and copy the key value (`AIza...`).

---

## Step 4: Deploy Backend on Render Free ($0)

1. Sign in at **https://dashboard.render.com** with GitHub.
2. Click **New +** → **Web Service**.
3. Connect repository: **`ayanmca2026/logsage-ai`**.
4. Configure settings:
   - **Name:** `logsage-ai-api`
   - **Region:** choose one closest to your Neon DB or users
   - **Branch:** `main`
   - **Language:** **`Docker`**
   - **Root Directory:** *(leave blank — `.` repo root)*
   - **Dockerfile Path:** **`./backend/Dockerfile.lite`**
   - **Instance Type:** **`Free`** (`$0 / month`, 512 MB RAM)
5. Under **Advanced → Health Check Path**, set: `/health`
6. Add **Environment Variables**:

| Key | Value |
| :--- | :--- |
| `ENVIRONMENT` | `production` |
| `DEBUG` | `false` |
| `LOG_LEVEL` | `INFO` |
| `SECRET_KEY` | *(generate any random 32+ character string)* |
| `DATABASE_URL` | *(your Neon non-pooled `postgresql://...` URL, no quotes)* |
| `CORS_ORIGINS` | `http://localhost:5173` *(update in Step 6)* |
| `STORAGE_DIR` | `/tmp/logsage_storage` |
| `EMBEDDING_MODEL_NAME` | `hash` |
| `LLM_PROVIDER` | `gemini` *(or `disabled`)* |
| `LLM_MODEL` | `gemini-2.0-flash` |
| `LLM_API_KEY` | *(your Gemini API key, no quotes)* |
| `MAX_UPLOAD_SIZE_MB` | `25` |

7. Click **Create Web Service** and wait for the Docker build and startup migration (`alembic upgrade head`) to complete.
8. Verify your Render URL (`https://<your-service>.onrender.com`):
   - `/health` → `"status": "healthy"`, `"ml_model_ready": true`
   - `/ready` → `"status": "ready"`, `"database": "connected"`
   - `/docs` → FastAPI Swagger UI

---

## Step 5: Deploy Frontend on Vercel ($0)

1. Sign in at **https://vercel.com** with GitHub.
2. Click **Add New…** → **Project** → import **`ayanmca2026/logsage-ai`**.
3. Configure:
   - **Root Directory:** **`frontend`** *(click Edit and select `frontend`)*
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
4. Add Environment Variable:
   - **`VITE_API_BASE_URL`** = `https://<your-service>.onrender.com/api/v1`
5. Click **Deploy** and copy your live `https://<your-app>.vercel.app` URL.

---

## Step 6: Update `CORS_ORIGINS` on Render

1. Return to **Render Dashboard** → `logsage-ai-api` → **Environment**.
2. Update **`CORS_ORIGINS`** to your exact Vercel origin (no trailing slash):
   ```text
   https://<your-app>.vercel.app
   ```
3. Save changes (Render restarts the backend automatically).

---

## Free-Tier Notes
- **Render Free Sleep:** Free web services spin down after 15 minutes of inactivity; the first request after sleep takes ~30–50 seconds to wake up.
- **Neon Auto-Suspend:** Neon Free pauses compute after 5 minutes of inactivity and wakes in ~1–3 seconds.
- **Ephemeral `/tmp` Disk:** All database records (users, parsed logs, anomalies, incidents, AI explanations) remain persisted in Neon, and PDF reports regenerate dynamically on download.
