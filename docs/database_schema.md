# LogSage AI — Database Schema

The database uses PostgreSQL in production (via `psycopg2-binary`) and SQLAlchemy 2 ORM models managed with Alembic migrations (`backend/alembic/versions/0001_initial_schema.py`).

## Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ log_files : owns
    users ||--o{ log_entries : owns
    users ||--o{ anomalies : owns
    users ||--o{ incidents : owns
    users ||--o{ reports : owns
    log_files ||--o{ log_entries : contains
    log_files ||--o{ anomalies : produces
    log_files ||--o{ incidents : triggers
    log_entries ||--o{ anomalies : representative_of
    incidents ||--o{ incident_logs : links
    log_entries ||--o{ incident_logs : referenced_in
    anomalies ||--o{ incident_logs : linked_to
    incidents ||--o{ reports : exports

    users {
        int id PK
        string email UK
        string full_name
        string hashed_password
        string role
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    log_files {
        int id PK
        int user_id FK
        string original_filename
        string stored_filename
        string storage_path
        string file_format
        int file_size_bytes
        string file_hash
        string status
        int total_lines
        int parsed_count
        int error_count
        int skipped_count
        json parse_errors_summary
        datetime created_at
        datetime updated_at
    }

    log_entries {
        int id PK
        int log_file_id FK
        int user_id FK
        int line_number
        datetime timestamp
        string severity
        string classification_method
        string source
        string component
        string error_code
        text message
        text normalized_template
        string template_hash
        text raw_line
        datetime created_at
    }

    anomalies {
        int id PK
        int user_id FK
        int log_file_id FK
        int log_entry_id FK
        datetime window_start
        datetime window_end
        boolean is_anomaly
        float anomaly_score
        float raw_decision_score
        string severity
        string model_name
        json contributing_features
        text summary
        datetime detected_at
        datetime created_at
    }

    incidents {
        int id PK
        int user_id FK
        int log_file_id FK
        string title
        text description
        string fingerprint
        string severity
        string status
        string source
        int occurrence_count
        datetime first_occurrence
        datetime last_occurrence
        json ai_explanation
        json suggested_steps
        string explanation_mode
        datetime created_at
        datetime updated_at
    }

    incident_logs {
        int id PK
        int incident_id FK
        int log_entry_id FK
        int anomaly_id FK
        datetime created_at
    }

    reports {
        int id PK
        int user_id FK
        int incident_id FK
        string title
        string file_path
        json summary_snapshot
        datetime generated_at
    }
```

## Key Constraints & Indexes

- **`log_files`**: Unique constraint `uq_user_file_hash(user_id, file_hash)` prevents duplicate uploads of identical file contents per user.
- **`log_entries`**: Composite indexes `ix_log_entries_user_severity(user_id, severity)` and `ix_log_entries_file_timestamp(log_file_id, timestamp)` accelerate dashboard aggregations and paginated Log Explorer queries.
- **`incidents`**: Composite indexes `ix_incidents_user_status(user_id, status)` and `ix_incidents_user_fingerprint(user_id, fingerprint)` support deduplication against active `OPEN` / `INVESTIGATING` incidents.
- **`incident_logs`**: Unique constraint `uq_incident_log_entry(incident_id, log_entry_id)` avoids duplicate log links when occurrences merge.
