# LogSage AI

**Intelligent Log Analysis. Smarter Incident Investigation.**

LogSage AI is a full-stack AI-powered application log analysis and incident investigation platform built with **FastAPI**, **React 19**, **PostgreSQL**, **Scikit-learn (Isolation Forest)**, **Drain3**, **FAISS**, and **ReportLab**.

---

## 1. Problem Statement

When production services fail, developers and DevOps engineers must sift through thousands of unstructured and heterogeneous log lines (`.txt`, `.log`, `.csv`, `.json`) to identify root causes. LogSage AI automates the initial investigation pipeline:

**Upload Logs -> Validate -> Parse -> Classify Severity -> Extract Window Features -> Detect Anomalies -> Group Errors -> Create Incidents -> Retrieve Documentation (RAG/FAISS) -> Generate Explanation -> Dashboard & PDF Reports**

---

## 2. Key Features

- **JWT Authentication & User Isolation**: Bcrypt password hashing, signed JWT bearer tokens, protected routes, and strict per-user ownership across files, logs, anomalies, incidents, and reports.
- **Multi-Format Log Ingestion**: Drag-and-drop upload for `.txt`/`.log`, `.csv`, and `.json`/NDJSON with extension, size (`<= 25 MB`), binary-content, and SHA-256 duplicate checks. Tracks parsed, skipped, and malformed lines without silent drops.
- **Deterministic Severity Classification**: Explicit log-level extraction and modular regex keyword rules classifying `CRITICAL`, `ERROR`, `WARNING`, `INFO`, `DEBUG`, and `UNKNOWN` (intentionally rule-based rather than ML).
- **Drain3 Error Grouping**: Masks variable tokens (`<UUID>`, `<IP>`, `<TIMESTAMP>`, `<HEX>`, `<NUM>`) and extracts normalized templates via Drain3 to group recurring errors and deduplicate incidents.
- **ML Anomaly Detection (Isolation Forest)**: Trained on real **LogHub `BGL_2k`** logs using 10 time-windowed numerical features (`StandardScaler` + `IsolationForest`), producing `[0.0, 1.0]` normalized risk scores and per-feature z-score explanations.
- **RAG-Powered Incident Explanations**: Indexes 9 internal troubleshooting runbooks in a persistent **FAISS `IndexFlatIP`** vector store. Supports **OpenAI / OpenAI-compatible / Gemini** LLMs with prompt-injection defenses and secret redaction, plus a deterministic **rule-based RAG fallback** when no LLM API key is configured.
- **Interactive Analytics Dashboard**: Real-time Recharts visualizations for log volume trends, error/warning trends, severity distributions, anomaly spikes, and top recurring templates.
- **PDF Investigation Reports**: One-click ReportLab PDF generation and download per incident.

---

## 3. Screenshots

Captured application screenshots can be placed in [`docs/screenshots/`](docs/screenshots/). *(No fabricated screenshots are included.)*

---

## 4. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL, PyJWT, bcrypt, ReportLab |
| **Log Processing** | Python Regex, Drain3, Pandas |
| **Machine Learning** | Pandas, NumPy, Scikit-learn (Isolation Forest, StandardScaler), Joblib, Matplotlib |
| **GenAI / RAG** | FAISS (`faiss-cpu`), Sentence Transformers (`all-MiniLM-L6-v2` + hash fallback), LangChain Text Splitters, HTTPX (OpenAI / Gemini) |
| **Frontend** | React 19, Vite, Tailwind CSS, React Router, Axios, Recharts, Lucide React |
| **Testing** | Pytest, FastAPI TestClient, HTTPX, Vitest, React Testing Library |
| **Deployment** | Docker, Docker Compose, Nginx, Render-compatible backend, Vercel-compatible frontend |

---

## 5. Architecture & Data Flow Diagrams

Detailed architectural documentation is available in [`docs/architecture.md`](docs/architecture.md).

### DFD Level 0 (Context)

```mermaid
flowchart LR
    Engineer(["Developer / DevOps Engineer"]) -->|"Log files (TXT/CSV/JSON), Auth, Queries"| System["LogSage AI Platform"]
    System -->|"Dashboards, Anomalies, Incidents, RAG Explanations, PDF Reports"| Engineer
    KB[("Troubleshooting Runbooks")] -->|"FAISS Indexed Docs"| System
    LLM(["Optional LLM Provider"]) <-->|"Sanitized RAG Context / JSON"| System
```

### DFD Level 1 (Core Subsystems)

```mermaid
flowchart TD
    U(["User"]) -->|"Register / Login"| A["1.0 Auth Service"]
    A <--> DB1[("users")]
    U -->|"Upload Log File"| B["2.0 Log Parser, Classifier & Drain3"]
    B --> DB2[("log_files / log_entries")]
    DB2 --> C["3.0 ML Anomaly Detector (Isolation Forest)"]
    C --> DB3[("anomalies")]
    DB2 & DB3 --> D["4.0 Incident Grouping & Deduplication"]
    D <--> DB4[("incidents / incident_logs")]
    D --> E["5.0 RAG Explanation Engine (FAISS + LLM/Fallback)"]
    E --> DB4
    DB2 & DB3 & DB4 --> F["6.0 Analytics & ReportLab PDF Export"]
    F --> DB5[("reports")]
```

### DFD Level 2 (Ingestion -> ML -> RAG)

```mermaid
flowchart TD
    In["Log Upload (.txt/.log/.csv/.json)"] --> V["Validate ext, size <= 25MB, non-binary, SHA-256"]
    V --> P["Parse fields + redact credentials"]
    P --> Cls["Rule-based Severity Classification"]
    Cls --> T["Drain3 Template Normalization"]
    T --> W["60s Windowing (fallback batch=15) -> 10 Numerical Features"]
    W --> S["StandardScaler -> IsolationForest (threshold=0.005417)"]
    S --> Inc["Fingerprint Deduplication -> Incident"]
    Inc --> F["FAISS Top-3 Retrieval -> LLM or Rule-Based Fallback -> PDF"]
```

---

## 6. Database Schema & API Reference

- **Database Schema & ERD**: [`docs/database_schema.md`](docs/database_schema.md) (7 tables: `users`, `log_files`, `log_entries`, `anomalies`, `incidents`, `incident_logs`, `reports`)
- **API Reference**: [`docs/api_documentation.md`](docs/api_documentation.md) (Swagger UI at `/docs` when running)

---

## 7. ML Pipeline, Dataset & Baseline Metrics

Full ML methodology and audit details are documented in [`docs/ml_pipeline.md`](docs/ml_pipeline.md).

- **Dataset**: Real **LogHub `BGL_2k`** (`ml/data/raw/BGL_2k.log`, 2,000 log lines, `is_synthetic: false`)
- **Windowing**: 1,380 total windows (`window_seconds=60`, `fallback_batch_size=15`), split chronologically into 965 train / 415 test windows (`39` positive, `376` negative)
- **Leakage Controls**: `StandardScaler` and `IsolationForest` fit strictly on normal training windows (`y_train == 0`); `decision_threshold` (`0.005417`) calibrated strictly on the training split (`train_calibrated_f1 = 0.5952`)

| Metric | Measured Test Result (`n = 415`) |
| :--- | ---: |
| Precision | `0.1351` |
| Recall | `0.6410` |
| F1-score | `0.2232` |
| ROC-AUC | `0.6420` |
| Confusion Matrix | `TN=216, FP=160, FN=14, TP=25` |

---

## 8. RAG Architecture

- **Knowledge Base**: 9 markdown runbooks in `backend/knowledge_base/` (database failures, network connectivity, HTTP 500s, timeouts, memory, CPU, auth failures, disk space, Python exceptions).
- **Vector Store**: `langchain-text-splitters` -> `EmbeddingService` (`sentence-transformers/all-MiniLM-L6-v2`, with deterministic offline hash fallback) -> persistent `FAISS IndexFlatIP` in `backend/storage/faiss_index/`.
- **Security**: Secret redaction before storage/prompting, XML delimiter isolation (`<untrusted_log_evidence>`), strict hypothesis vs. evidence separation, and zero command execution.
- **Fallback**: Works cleanly out-of-the-box with `LLM_PROVIDER=disabled`.

---

## 9. Setup, Training, Testing & Deployment

### Environment Configuration

Copy the example environment files and set a secure `SECRET_KEY` and PostgreSQL credentials:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

### Local Backend Startup

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt

cd backend
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Local Frontend Startup

```bash
cd frontend
npm install
npm run dev
```

### ML Training & Evaluation

```bash
python ml/scripts/train.py
python ml/scripts/evaluate.py
```

### Running Tests

```bash
# Backend (from repository root, uses isolated SQLite test DB)
pytest tests -v

# Frontend (from frontend/)
npm run test
npm run build
```

### Docker Compose

```bash
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API & Swagger: `http://localhost:8000/docs`

### Render / Vercel Production Deployment & Persistent Storage

Detailed step-by-step instructions are in [`docs/deployment_guide.md`](docs/deployment_guide.md) and [`docs/final_audit_report.md`](docs/final_audit_report.md).

- **Backend (Render)**: Configured via [`render.yaml`](render.yaml) using Docker context `.` and `backend/Dockerfile` (`alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`). Uses a Standard plan (2 GB RAM recommended for `sentence-transformers` + `torch` + `faiss-cpu`) and a persistent disk mounted at `/var/data/logsage` (`STORAGE_DIR=/var/data/logsage`) so uploaded logs, generated PDF reports, and FAISS indexes survive container restarts.
- **Database (Managed PostgreSQL)**: Supply `DATABASE_URL` (`postgres://` / `postgresql://` are automatically normalized to `postgresql+psycopg2://` in `config.py`). Health & readiness probes are exposed at `/health` and `/ready`.
- **Frontend (Vercel)**: Root directory `frontend`, build command `npm run build`, output directory `dist`, SPA rewrites via [`frontend/vercel.json`](frontend/vercel.json), and `VITE_API_BASE_URL=https://<your-backend-domain>/api/v1`.
- **Security Controls**: Bcrypt password hashing, HS256 JWTs, strict `user_id` ownership scoping across all endpoints, wildcard CORS rejection in production, secret redaction before DB/RAG/PDF persistence, and XML-delimited prompt-injection defenses.

---

## 10. Known Limitations & Future Improvements

- **BGL_2k False Positives**: In `BGL_2k`, non-alert `FATAL` logs appear more frequently in the later test period than the early normal training period, producing `FP=160` on the 2,000-line sample. Training on a larger BGL dataset with template-novelty features can reduce false positives.
- **In-Memory Rate Limiter**: Current sliding-window rate limiting in `security.py` is process-local; multi-worker production deployments should back it with Redis.
- **Future Improvements**: Live log streaming (WebSockets/SSE), Slack/PagerDuty incident webhooks, and multi-tenant RBAC teams.
