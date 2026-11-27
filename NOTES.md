# Code walkthrough notes

## app/config.py
Centralises configuration in environment-backed settings. This avoids scattering operational values through application code and makes deployments configurable.

## app/database.py
Creates the SQLite schema and configures WAL, synchronous mode and busy timeout. WAL allows readers to proceed while writes are committed; busy timeout reduces immediate lock failures.

## app/cache.py
Implements the cache repository. `make_key` creates a stable hash. `get` distinguishes fresh from stale entries. `set` uses an UPSERT so refreshes are atomic at the SQL statement level, then prunes expired and least-recently-used entries.

## app/services/api_client.py
Separates upstream HTTP concerns from route handling. It applies timeouts, connection limits, concurrency bounds, host allow-listing and DNS/IP checks. Redirects are disabled so an approved host cannot redirect the client to an unapproved destination.

## app/main.py
Defines the HTTP interface and application lifecycle. The route checks the cache, acquires a per-key lock on misses, checks again, then fetches upstream. The second check prevents duplicate work when another request populated the cache while this request waited.

## tests/test_cache.py
Uses an ASGI transport to test the app without starting a real network server. These initial tests cover health and host allow-list enforcement; they do not yet prove every resilience property.
