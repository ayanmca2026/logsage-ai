# LogSage AI — Free Deployment Guide (Neon + Hugging Face Spaces + Vercel + Gemini)

This stack runs **LogSage AI** with full ML (`IsolationForest` + `scikit-learn`) and full RAG (`sentence-transformers` + `FAISS`) at **$0/month**:

- **Database**: Neon Serverless PostgreSQL (Free, never expires)
- **Backend**: Hugging Face Spaces Docker SDK (Free **16 GB RAM / 2 vCPU**, port `7860`)
- **Frontend**: Vercel Hobby Tier (Free)
- **LLM**: Google AI Studio Gemini Free Tier (or `disabled` rule-based fallback)

---

## Step 1: Create Free PostgreSQL on Neon

1. Sign up at **https://neon.tech** (free, no credit card required).
2. Create a project (e.g., `logsage-ai`).
3. Click **Connect** → select **Connection string** (format: `postgresql://neondb_owner:...@ep-...aws.neon.tech/neondb?sslmode=require`).
4. Copy and save this connection string safely. *(Do not share or commit it.)*

---

## Step 2: Get Free Gemini API Key (Optional)

1. Open **https://aistudio.google.com/app/apikey**.
2. Click **Create API key** and copy it.
   *(If you skip this, set `LLM_PROVIDER=disabled` and LogSage AI will use its built-in FAISS rule-based fallback.)*

---

## Step 3: Deploy Backend on Hugging Face Spaces (16 GB RAM Free)

1. Sign up / log in at **https://huggingface.co**.
2. Go to **Spaces** → **Create new Space**:
   - **Space name:** `logsage-ai-backend`
   - **Select Space SDK:** **Docker** → choose **Blank**
   - **Space hardware:** **CPU basic · 2 vCPU · 16 GB RAM · Free**
   - **Visibility:** Public or Private
3. Open your new Space's **Settings** → **Variables and secrets**:
   - **Secrets** (private):
     - `DATABASE_URL` = *(paste your Neon `postgresql://...` connection string)*
     - `SECRET_KEY` = *(any random 32+ character string)*
     - `LLM_API_KEY` = *(paste your Gemini API key, or leave blank if `disabled`)*
   - **Variables**:
     - `ENVIRONMENT` = `production`
     - `CORS_ORIGINS` = `http://localhost:5173` *(update in Step 5 after Vercel deploys)*
     - `LLM_PROVIDER` = `gemini` *(or `disabled`)*
     - `LLM_MODEL` = `gemini-2.0-flash`
     - `EMBEDDING_MODEL_NAME` = `sentence-transformers/all-MiniLM-L6-v2`
     - `MAX_UPLOAD_SIZE_MB` = `25`
4. Push your code to the Space using **either**:
   - **Option A (Automatic via GitHub Actions):**
     In your GitHub repo (`ayanmca2026/logsage-ai`) → **Settings → Secrets and variables → Actions**:
     - Add Secret `HF_TOKEN` (from `huggingface.co/settings/tokens` with `write` permission)
     - Add Variable `HF_SPACE_ID` = `<your-hf-username>/logsage-ai-backend`
     - Trigger **Actions → Sync Backend to Hugging Face Space → Run workflow**
   - **Option B (Direct PowerShell push from your PC):**
     Push from a temporary branch with the 7-line HF Space YAML header added to `README.md` (see instructions provided in chat).
5. Wait for the HF Space build to reach **Running**, then verify:
   - `https://<your-hf-username>-logsage-ai-backend.hf.space/health` → `"status": "healthy"`
   - `https://<your-hf-username>-logsage-ai-backend.hf.space/ready` → `"status": "ready", "database": "connected"`
   - `https://<your-hf-username>-logsage-ai-backend.hf.space/docs` → Swagger UI

---

## Step 4: Deploy Frontend on Vercel (Free)

1. Go to **https://vercel.com** → **Add New Project** → import `ayanmca2026/logsage-ai`.
2. Set **Root Directory** to **`frontend`**.
3. Confirm **Build Command** = `npm run build`, **Output Directory** = `dist`.
4. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://<your-hf-username>-logsage-ai-backend.hf.space/api/v1`
5. Click **Deploy** and copy your assigned `https://<your-app>.vercel.app` URL.

---

## Step 5: Connect CORS on Hugging Face Spaces

1. Go back to your Hugging Face Space → **Settings → Variables and secrets**.
2. Edit `CORS_ORIGINS` to your exact Vercel URL (no trailing slash):
   ```text
   https://<your-app>.vercel.app
   ```
3. The Space restarts automatically with the updated origin allowlist.

---

## Important Notes for Free Tier

- **Ephemeral Space Storage:** Hugging Face Spaces free storage resets if the Space rebuilds or restarts after 48h inactivity. All PostgreSQL data (users, parsed logs, anomalies, incidents, AI explanations) remains safely persisted in **Neon**, while PDF reports are regenerated dynamically on demand via `GET /api/v1/reports/{incident_id}/download`.
- **Cold Wake:** Neon Free auto-suspends after 5 minutes of inactivity; the first request after idle takes ~1–3 seconds while Neon wakes up (`connect_timeout=15` is configured).
