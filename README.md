# API Cache

An asynchronous Python API caching service built with FastAPI, HTTPX and SQLite.

## Features

- Persistent SQLite cache with WAL journaling
- Configurable time-to-live (TTL)
- Stale-if-error fallback
- Per-URL request coalescing to reduce cache stampedes
- Bounded upstream concurrency and HTTP timeouts
- Host allow-list and public-IP DNS validation
- Cache invalidation endpoint
- Health endpoints and automated tests

> This is a resilient cache service, not literally crash-proof. It uses durable storage and defensive failure handling, but production deployment still needs monitoring, backups, resource limits and operational recovery.

## Run locally

```bash
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs`.

## Example

The default allow-list permits `jsonplaceholder.typicode.com`.

```bash
curl "http://127.0.0.1:8000/cache?url=https%3A%2F%2Fjsonplaceholder.typicode.com%2Fposts%2F1"
```

The first successful request should return `X-Cache: MISS`; a subsequent request within the TTL should return `X-Cache: HIT`.

Invalidate an entry:

```bash
curl -X DELETE "http://127.0.0.1:8000/cache?url=https%3A%2F%2Fjsonplaceholder.typicode.com%2Fposts%2F1"
```

## Tests

```bash
pytest -q
```

## Engineering notes

### Cache key
A SHA-256 digest of the full URL is used as the primary key. This avoids storing long URLs as indexed keys and gives deterministic lookups.

### TTL and stale window
Fresh entries are served until `expires_at`. Expired entries remain available until `stale_until`, allowing a last-known-good response when the upstream service fails.

### SQLite durability
WAL journaling improves reader/writer concurrency. The cache is persistent across process restarts, although the database file still needs normal backup and disk-health practices.

### Cache stampede prevention
A per-URL asyncio lock ensures that concurrent requests in one application process do not all fetch the same missing URL at once. This is process-local; multi-worker deployments need a distributed lock or shared coordination mechanism.

### Security
Only HTTPS URLs on explicitly configured allowed hosts are accepted. DNS results are checked for public IP addresses, and redirects are disabled to reduce SSRF and redirect-bypass risk. The allow-list should remain narrow.

### Limitations / production hardening
- The in-memory lock registry should be bounded or periodically cleaned in a high-cardinality deployment.
- SQLite is appropriate for a small single-host service; use Redis or a dedicated shared cache for multi-instance deployments.
- Consider response-size limits, authentication, rate limiting, metrics, structured logs, and backup/restore procedures before public deployment.
- The test suite is a starting point; add expiry, stale fallback, concurrent-request and database-recovery tests before claiming production readiness.
