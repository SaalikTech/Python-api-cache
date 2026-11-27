import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query, Response
from app.cache import SQLiteCache
from app.database import initialise_database
from app.services.api_client import UpstreamClient

cache = SQLiteCache()
upstream = UpstreamClient()
_key_locks: dict[str, asyncio.Lock] = {}
_locks_guard = asyncio.Lock()


async def lock_for(key: str) -> asyncio.Lock:
    async with _locks_guard:
        return _key_locks.setdefault(key, asyncio.Lock())


@asynccontextmanager
async def lifespan(app: FastAPI):
    await initialise_database()
    await upstream.start()

    yield

    await upstream.close()

app = FastAPI(
    title="API Cache",
    description="A persistent asynchronous HTTP cache with TTL and stale-if-error behaviour.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health/live")
async def live():
    return {"status": "alive"}


@app.get("/health/ready")
async def ready():
    try:
        await initialise_database()
        return {"status": "ready"}
    except Exception:
        raise HTTPException(503, "Database is unavailable.")


@app.get("/cache")
async def get_cached_response(url: str = Query(..., min_length=10, max_length=2048)):
    entry = await cache.get(url)
    if entry and entry.fresh:
        return Response(
            entry.body,
            status_code=entry.status_code,
            media_type=entry.content_type,
            headers={"X-Cache": "HIT"},
        )

    key_lock = await lock_for(url)
    async with key_lock:
        # Recheck after acquiring the lock: another request may have filled the cache.
        entry = await cache.get(url)
        if entry and entry.fresh:
            return Response(
                entry.body,
                status_code=entry.status_code,
                media_type=entry.content_type,
                headers={"X-Cache": "HIT"},
            )

        try:
            status, content_type, body = await upstream.get(url)
            if 200 <= status < 300:
                await cache.set(url, status, content_type, body)
            return Response(
                body,
                status_code=status,
                media_type=content_type,
                headers={"X-Cache": "MISS"},
            )
        except (HTTPException, Exception) as exc:
            if entry:
                return Response(
                    entry.body,
                    status_code=entry.status_code,
                    media_type=entry.content_type,
                    headers={
                        "X-Cache": "STALE",
                        "Warning": '110 - "Response is stale"',
                    },
                )
            if isinstance(exc, HTTPException):
                raise exc
            raise HTTPException(
                502, "Upstream request failed and no cached response is available."
            )


@app.delete("/cache")
async def invalidate_cache(url: str = Query(..., min_length=10, max_length=2048)):
    deleted = await cache.delete(url)
    return {"deleted": deleted}


"""
Notes:
- app/ contains the application code.
- services/ separates external API communication from the main application.
- tests/ contains automated tests.
- config.py manages settings.
- database.py manages SQLite storage.
- cache.py handles caching logic.
- main.py connects everything through FastAPI.


ASGI stands for Asynchronous Server Gateway Interface.

It's a standard that allows Python web applications, such as FastAPI, to communicate with web servers.


Why does ASGI matter?
Traditional Python web applications often used WSGI (Web Server Gateway Interface).

ASGI supports asynchronous programming, which is particularly useful for our API cache because it needs to:
- Handle multiple requests concurrently.
- Wait for external APIs without blocking other requests.
- Perform asynchronous database operations.
Remember:
- ASGI = the communication standard.
- Uvicorn = the server.
- FastAPI = our application.
This is an important backend engineering concept.
"""
