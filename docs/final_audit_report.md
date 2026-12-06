# LogSage AI — Final Technical Audit Report

**Workspace:** `D:\MyProject\logsage-ai`  
**Audit Date:** 2026-12-07

---

## 1. Existing Functionality Verified

- **Backend API (`backend/app/main.py`)**: FastAPI application with lifespan setup, exception handler, CORS middleware, `/health`, `/ready`, and all 7 `/api/v1` routers (`auth`, `uploads`, `logs`, `anomalies`, `incidents`, `analytics`, `reports`).
- **ORM & Migrations**: 6 SQLAlchemy 2 models (`User`, `LogFile`, `LogEntry`, `Anomaly`, `Incident` + `IncidentLog`, `Report`) matching `backend/alembic/versions/0001_initial_schema.py`.
- **Log Ingestion & Processing**: Multi-format parser (`.txt`/`.log`, `.csv`, `.json`/NDJSON), explicit + rule-based severity classification, secret redaction before DB persistence, and Drain3 template mining/grouping.
- **ML Pipeline**: `ml/src/` modules, training/evaluation scripts, 4 notebooks, and saved `LogHub BGL_2k` artifacts in `ml/models/`.
- **RAG Engine**: 9 markdown troubleshooting runbooks in `backend/knowledge_base/`, LangChain chunker, SentenceTransformer + hash fallback embedder, persistent FAISS `IndexFlatIP`, OpenAI/Gemini LLM client + deterministic rule-based fallback.
- **Frontend**: React 19 + Vite + Tailwind dark-mode-first UI with `App.jsx`, `AuthContext`, `ProtectedRoute`, `Layout`, reusable components, and 8 functional pages.

---

## 2. Missing Functionality Identified During Audit

1. **Missing Database Readiness Endpoint**: `/health` existed as a lightweight liveness check, but there was no `/ready` endpoint executing `SELECT 1` against the database.
2. **Missing Cloud Provider Deployment Configs**: `render.yaml` (Render Blueprint) and `frontend/vercel.json` (SPA fallback rewrites) did not exist.
3. **Managed PostgreSQL URL & Pool Handling**: Managed Postgres providers often supply `postgres://` or bare `postgresql://` DSNs rather than `postgresql+psycopg2://`.

---

## 3. Defects Found & Fixed

| Defect | Root Cause | Fix Applied |
| :--- | :--- | :--- |
| `numpy.int64` Foreign Key failure on anomaly persistence | `ml/src/predict.py` returned `numpy.int64` from Pandas `meta_row["representative_entry_id"]`, causing `sqlite3.IntegrityError: FOREIGN KEY constraint failed` | Cast `log_entry_id` and `window_start`/`window_end` to native Python `int` and `datetime` in `ml/src/predict.py` and `backend/app/services/anomaly_service.py` |
| Broken import path in `LogTable.jsx` | Imported `../components/common/SeverityBadge` instead of `../common/SeverityBadge` | Fixed relative import in `frontend/src/components/logs/LogTable.jsx` |
| Redundant `/auth/me` request after login/register | `AuthContext` `useEffect([token])` triggered `/auth/me` right after `setSession` already stored the user | Added `skipMeFetchRef` in `frontend/src/context/AuthContext.jsx` |
| Windows Pytest `0xc0000008` crash on `faiss` import | `faiss` DLL loaded after `sklearn`/`numpy` triggered Windows `faulthandler` SEH trap | Imported `faiss` early in `tests/conftest.py` with `KMP_DUPLICATE_LIB_OK=TRUE` and configured `pytest.ini` |
| Starlette HTTP 413 deprecation warning | `upload_service.py` used deprecated `HTTP_413_REQUEST_ENTITY_TOO_LARGE` | Switched to `HTTP_413_CONTENT_TOO_LARGE` (with fallback) |
| Offline test stall on HuggingFace embedder | `SentenceTransformer` attempted network connection when uncached | Added `"hash"` / `"offline"` short-circuit in `EmbeddingService._ensure_model()` |

---

## 4. Security Findings & Mitigations

- **Secret Redaction**: `redact_sensitive_text()` masks Bearer tokens, JWTs, `password=/api_key=/token=` pairs, DSN passwords, and `sk-`/`ghp_`/`AKIA` keys in parsed logs, RAG evidence, and PDFs.
- **Prompt Injection Defense**: `_sanitize_untrusted_text()` in `backend/app/rag/explanation_engine.py` now neutralizes `<untrusted_log_evidence>`, `</untrusted_log_evidence>`, `<retrieved_docs>`, and `</retrieved_docs>` tags; system prompt instructs the LLM to treat evidence blocks strictly as untrusted data and never emit/execute shell commands.
- **CORS Hardening**: `Settings.cors_origins_list` now strips `"*"` whenever `ENVIRONMENT=production` because wildcard CORS with `allow_credentials=True` is insecure.
- **User Isolation**: Verified across `uploads`, `logs`, `anomalies`, `incidents`, `analytics`, and `reports` (`user_id == current_user.id` enforced on every query and mutation).
- **Remaining Security Note**: Raw uploaded files written to `STORAGE_DIR/uploads` are internal-only (not downloadable via any endpoint), though raw bytes on disk are stored unredacted until the upload is deleted; in-memory sliding-window rate limiting is single-process only.

---

## 5. Deployment Blockers & Resource Considerations

1. **Docker & PostgreSQL Not Running Locally**: Docker Desktop engine and a local PostgreSQL service are not running in this workstation environment, so live PostgreSQL migration and `docker compose up --build` container execution could not be verified locally.
2. **Memory Footprint on Free Hosting Tiers**: `backend/requirements.txt` includes `sentence-transformers` (which installs PyTorch) alongside `faiss-cpu`, `scikit-learn`, and `pandas`. This exceeds 512 MB RAM (Render Free tier). `render.yaml` specifies `plan: standard` (2 GB RAM) and a mounted persistent disk at `/var/data/logsage`.
3. **Ephemeral Container Storage**: Without `STORAGE_DIR` pointing to a persistent disk (or external object storage), uploaded files, generated PDFs, and cached FAISS indexes would reset on container redeploys.

---

## 6. Remaining Limitations

- **ML Precision on `BGL_2k`**: Test precision (`0.1351`) and `FP = 160` stem from non-alert `FATAL` logs appearing more frequently in the later chronological test slice than in the early normal training slice. Preserved honestly without test-label tuning.
- **Remote Cloud Deployment**: Render, Vercel, and managed PostgreSQL resources have not yet been provisioned or smoke-tested against live public URLs.
