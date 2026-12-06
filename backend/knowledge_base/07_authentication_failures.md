# Authentication & Authorization Failures

## Overview
Auth issues appear as `401 Unauthorized`, `403 Forbidden`, `InvalidTokenError`, `ExpiredSignatureError`, `invalid credentials`, or sudden spikes in failed login attempts.

## Common Root Causes
1. Expired JWT access tokens or clock skew between auth issuer and API verifier.
2. Mismatched `SECRET_KEY` across multiple backend replicas or restarted container with ephemeral secret.
3. Credential stuffing / brute-force login attempts triggering rate limits or account lockouts.
4. Missing `Authorization: Bearer <token>` header or cross-user resource access attempts (403/404).

## Investigation Steps
1. Distinguish 401 (missing/invalid/expired token) from 403 (authenticated user lacks resource permission).
2. Confirm all backend instances share the same `SECRET_KEY` and `JWT_ALGORITHM` via environment configuration.
3. Inspect client IP distribution and request frequency on `/auth/login` to detect automated attacks.
4. Verify logs redact raw JWTs, passwords, and API keys before storage.

## Corrective Actions
- Enforce consistent `SECRET_KEY` management via environment variables or secret manager in production.
- Apply sliding-window rate limiting on login/registration endpoints and return uniform error messages on failed logins.
- Prompt clients to refresh/re-authenticate cleanly on 401 responses.
