# STRIKE//OS Production Security Policy & Threat Model

**Date:** 2026-10-27  
**Status:** Enforced in Middleware & API Routers  
**Modules:** `gl_engine/admin_auth.py`, `gl_engine/security_middleware.py`, `gl_engine/web_app.py`

---

## 1. Authentication & Authorization Architecture

1. **Bearer Token Protection**:
   - All persistent mutation endpoints (`/teams/save`, `/api/fusion/run-pipeline`, `/api/trigger/*`, `/api/v1/live/verify-xi`) require an `Authorization: Bearer <CRICKET_ADMIN_TOKEN>` header.
   - If `CRICKET_ADMIN_TOKEN` is unset in the environment, mutation endpoints **fail closed** with `HTTP 503 Service Unavailable`.
   - Constant-time secret comparison (`secrets.compare_digest`) is enforced to prevent timing attacks.
2. **Read-Only Public Access**:
   - Fixture discovery, venue statistics, and read-only fantasy scoring rules are accessible without administrative privileges.

---

## 2. Defensive Security Middleware

### HTTP Response Security Headers
Every response emitted by the FastAPI backend carries:
- `X-Content-Type-Options: nosniff` (prevents MIME type sniffing)
- `X-Frame-Options: DENY` (clickjacking defense)
- `X-XSS-Protection: 1; mode=block`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy: geolocation=(), microphone=(), camera=()`

### Request Payload Bounding
- `ContentSizeLimitMiddleware` enforces a 1 MiB limit on the actual ASGI request body, including streamed requests. Excess bodies return HTTP 413; malformed lengths return HTTP 400. Infrastructure-level request timeouts and concurrent request limits are still necessary.

### Per-IP Rate Limiting
- `IPRateLimiterMiddleware` tracks client IP requests in a 60-second sliding window.
- Traffic exceeding 240 requests/minute receives HTTP 429. The in-process limiter tracks at most 4,096 active client identities, expires idle entries, and exempts health/readiness checks. This is per process, not a distributed gateway rate limit.

---

## 3. Strict CORS Isolation

- **Production Rules**: In `CRICKET_ENV=production`, wildcard CORS (`"*"`) is strictly prohibited. The application will raise a startup error if configured with wildcards.
- **Allowed Origins**: Explicitly enumerated via `CRICKET_ALLOWED_ORIGINS` (defaulting to local development ports only).

---

## 4. Secret Hygiene & Logging Guarantees

- Zero API keys, tokens, or credentials are hardcoded into Git.
- Authorization headers and provider secrets are masked in application logs and tracebacks.

