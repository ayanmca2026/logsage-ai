# LogSage AI — API Documentation

Base URL (local dev / Nginx proxy): `/api/v1`  
Interactive OpenAPI docs: `GET /docs` (Swagger UI) and `GET /redoc`

All endpoints except `/health`, `/api/v1/auth/register`, and `/api/v1/auth/login` require an `Authorization: Bearer <jwt_token>` header. All user resources (`log_files`, `log_entries`, `anomalies`, `incidents`, `reports`) are strictly scoped to `current_user.id`.

## Health & Readiness

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | No | Lightweight liveness check, ML model readiness, configured `llm_provider` |
| `GET` | `/ready` | No | Readiness probe verifying live database connectivity (`SELECT 1`), ML artifacts, and KB directory (`200` or `503`) |

## Authentication (`/api/v1/auth`)

| Method | Endpoint | Request Body | Response Schema | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/auth/register` | `{email, full_name, password}` (`password >= 8` chars) | `TokenResponse` (`201`) | Returns `409` on duplicate email |
| `POST` | `/auth/login` | `{email, password}` | `TokenResponse` (`200`) | Returns `401` on bad credentials |
| `GET` | `/auth/me` | — | `UserResponse` (`200`) | Returns current authenticated user profile |

## Log Uploads (`/api/v1/uploads`)

| Method | Endpoint | Request | Response Schema | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/uploads` | `multipart/form-data` (`file`: `.txt`, `.log`, `.csv`, `.json`) | `UploadResponse` (`201`) | Validates size (<= 25 MB), non-binary, SHA-256 deduplication (`409`); parses, classifies, runs ML anomaly detection & incident grouping |
| `GET` | `/uploads` | — | `LogFileListResponse` | Lists user's uploaded files (`items`, `total`) |
| `GET` | `/uploads/{file_id}` | — | `LogFileResponse` | Returns file metadata and parse summary (`404` if not owned) |
| `DELETE` | `/uploads/{file_id}` | — | `204 No Content` | Deletes file record, stored file, and cascading logs/anomalies |

## Log Explorer (`/api/v1/logs`)

| Method | Endpoint | Query Parameters | Response Schema | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/logs` | `file_id`, `severity`, `source`, `search`, `start_date`, `end_date`, `page` (1-indexed, default `1`), `page_size` (default `25`, max `200`) | `PaginatedLogsResponse` | `{items, total, page, page_size, total_pages}` |
| `GET` | `/logs/groups` | `file_id`, `limit` (default `10`, max `50`) | `List[ErrorGroupResponse]` | Groups `CRITICAL`/`ERROR`/`WARNING` logs by Drain3 `template_hash` |
| `GET` | `/logs/{log_id}` | — | `LogEntryResponse` | Single log entry detail |

## Anomalies (`/api/v1/anomalies`)

| Method | Endpoint | Parameters | Response Schema | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/anomalies/detect/{file_id}` | Path `file_id` | `AnomalyDetectionRunResponse` | Re-runs Isolation Forest on parsed logs; refreshes incidents; degrades safely if artifacts missing |
| `GET` | `/anomalies` | `file_id`, `severity`, `page` (default `1`), `page_size` (default `20`, max `100`) | `PaginatedAnomaliesResponse` | Sorted by `anomaly_score` descending |
| `GET` | `/anomalies/{anomaly_id}` | Path `anomaly_id` | `AnomalyResponse` | Includes `contributing_features` z-scores |

## Incidents (`/api/v1/incidents`)

| Method | Endpoint | Parameters / Body | Response Schema | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/incidents` | `status`, `severity`, `search`, `page` (default `1`), `page_size` (default `20`) | `PaginatedIncidentsResponse` | Ordered by `last_occurrence` descending |
| `GET` | `/incidents/{incident_id}` | Path `incident_id` | `IncidentDetailResponse` | Includes `ai_explanation`, `related_logs`, `related_anomalies` |
| `PATCH` | `/incidents/{incident_id}` | `{status?, severity?, title?}` | `IncidentSummaryResponse` | Valid `status`: `OPEN`, `INVESTIGATING`, `RESOLVED`, `CLOSED` |
| `POST` | `/incidents/{incident_id}/explain` | Path `incident_id` | `StructuredExplanation` | Runs FAISS RAG retrieval + LLM or rule-based fallback and persists result |

## Analytics (`/api/v1/analytics`)

| Method | Endpoint | Query Parameters | Response Schema | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/analytics/overview` | `file_id`, `severity`, `start_date`, `end_date` | `AnalyticsOverviewResponse` | Counts by file, severity, anomaly, incident status, and ML readiness |
| `GET` | `/analytics/trends` | `file_id`, `severity`, `start_date`, `end_date` | `AnalyticsTrendsResponse` | Up to 30 recent minute-level buckets + top 8 `common_error_patterns` |
| `GET` | `/analytics/severity` | `file_id`, `start_date`, `end_date` | `AnalyticsSeverityResponse` | `log_severity_distribution` & `incident_severity_distribution` |

## Reports (`/api/v1/reports`)

| Method | Endpoint | Parameters | Response Schema | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/reports` | — | `ReportListResponse` | History of generated reports for current user |
| `GET` | `/reports/{incident_id}` | `regenerate` (bool, default `true`) | `ReportResponse` | Generates/returns ReportLab PDF metadata |
| `GET` | `/reports/{incident_id}/download` | Path `incident_id` | `application/pdf` stream | Downloads `logsage_incident_{id}_report.pdf` |
