# LogSage AI — System Architecture

## 1. High-Level Architecture

LogSage AI follows a modular monolithic architecture with a React 19 single-page frontend, a FastAPI REST API backend, a scikit-learn Isolation Forest ML pipeline, a FAISS + Sentence Transformers RAG explanation engine, and a PostgreSQL relational database.

```mermaid
flowchart LR
    User["Developer / DevOps Engineer"] -->|"React SPA (Vite / Nginx)"| FE["Frontend (React 19 + Tailwind + Recharts)"]
    FE -->|"Axios + JWT Bearer (/api/v1/*)"| API["FastAPI Backend"]
    API --> Auth["JWT & Bcrypt Security"]
    API --> Parser["Multi-Format Parser + Rule Classifier"]
    Parser --> Grouping["Drain3 Template Miner"]
    API --> ML["Isolation Forest Predictor (ml/src)"]
    API --> RAG["FAISS Vector Store + Retriever"]
    RAG -->|"Disabled / Mocked / Configured"| LLM["External LLM (OpenAI / Gemini) or Rule Fallback"]
    API --> PDF["ReportLab PDF Generator"]
    API --> DB[("PostgreSQL (SQLAlchemy 2 + Alembic)")]
    ML --> Artifacts["ml/models/*.joblib + metadata.json"]
    RAG --> KB["backend/knowledge_base/*.md"]
```

## 2. Data Flow Diagrams

### DFD Level 0 — Context Diagram

```mermaid
flowchart LR
    Engineer(["Engineer / Admin"]) -->|"Log files (TXT/CSV/JSON), Queries, Auth"| System["LogSage AI Platform"]
    System -->|"Dashboards, Anomalies, Incidents, AI Explanations, PDF Reports"| Engineer
    KB[("Troubleshooting Runbooks")] -->|"Indexed Knowledge"| System
    LLM(["Optional LLM Provider"]) <-->|"Sanitized RAG Prompt / JSON Explanation"| System
```

### DFD Level 1 — Core Processing Pipeline

```mermaid
flowchart TD
    U(["User"]) -->|"1. Register / Login"| P1["1.0 Auth & Access Control"]
    P1 <-->|"Users"| DS1[("users")]

    U -->|"2. Upload Log File"| P2["2.0 Validate, Parse & Classify"]
    P2 -->|"Parsed Entries + Templates"| DS2[("log_files / log_entries")]

    DS2 -->|"3. Window Feature Extraction"| P3["3.0 ML Anomaly Detection (Isolation Forest)"]
    DS_ML[("ml/models artifacts")] --> P3
    P3 -->|"Scored Anomalies"| DS3[("anomalies")]

    DS2 --> P4["4.0 Error Grouping & Incident Management"]
    DS3 --> P4
    P4 <-->|"Deduplicated Incidents"| DS4[("incidents / incident_logs")]

    DS4 --> P5["5.0 RAG Explanation Engine"]
    DS_KB[("FAISS Index + Knowledge Base")] --> P5
    P5 -->|"Structured Explanation"| DS4

    DS2 & DS3 & DS4 --> P6["6.0 Analytics & PDF Reporting"]
    P6 -->|"Charts, Metrics & PDF"| U
    P6 -->|"Report Metadata"| DS5[("reports")]
```

### DFD Level 2 — Log Processing, ML Inference & RAG Explanation

```mermaid
flowchart TD
    Raw["Uploaded File (.txt/.log/.csv/.json)"] --> Val["Validate ext, size <= 25MB, non-binary, SHA-256 dedup"]
    Val --> Parse["Parse timestamp, source, component, error_code, message + redact secrets"]
    Parse --> Cls["Classify Severity (explicit level or deterministic regex rules)"]
    Cls --> Drain["Drain3 Template Mining + token masking"]
    Drain --> Win["Aggregate into 60s time windows (fallback batch=15) -> 10 numerical features"]
    Win --> Scale["StandardScaler.transform()"]
    Scale --> IF["IsolationForest.decision_function() < 0.005417"]
    IF --> Dedup["Group CRITICAL/ERROR/anomalous entries by fingerprint -> Create/Update Incident"]
    Dedup --> Ret["FAISS IndexFlatIP Top-3 Chunk Retrieval"]
    Ret --> Mode{"LLM_PROVIDER configured?"}
    Mode -->|"Yes"| CallLLM["Sanitized XML-delimited prompt -> OpenAI / Gemini JSON output"]
    Mode -->|"No / Failure"| Fallback["Deterministic Rule-Based RAG Fallback"]
    CallLLM & Fallback --> Store["Persist structured explanation -> Export ReportLab PDF"]
```

## 3. Backend Module Organization

- `backend/app/api/v1/`: REST route handlers (`auth`, `uploads`, `logs`, `anomalies`, `incidents`, `analytics`, `reports`)
- `backend/app/core/`: Settings (`pydantic-settings`), JWT/bcrypt/redaction/rate-limiting (`security.py`), logging config
- `backend/app/db/`: SQLAlchemy engine builder (`database.py`) and request session generator (`session.py`)
- `backend/app/models/`: SQLAlchemy 2 ORM models with user-ownership foreign keys and cascade deletes
- `backend/app/schemas/`: Pydantic v2 request/response contracts
- `backend/app/services/`: Business logic cleanly decoupled from HTTP routers
- `backend/app/rag/`: Document loader, text splitter, embedder (SentenceTransformers + hash fallback), FAISS store, retriever, explanation engine
