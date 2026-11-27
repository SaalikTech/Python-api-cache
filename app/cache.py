
import hashlib
import time
from dataclasses import dataclass

from app.database import connect
from app.config import settings


@dataclass
class CacheEntry:
    status_code: int
    content_type: str
    body: bytes
    fresh: bool


def make_key(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


class SQLiteCache:

    async def get(self, url: str) -> CacheEntry | None:
        now = time.time()
        db = await connect()

        try:
            cursor = await db.execute(
                """SELECT status_code, content_type, body, expires_at, stale_until
                   FROM cache_entries
                   WHERE cache_key = ? AND stale_until > ?""",
                (make_key(url), now),
            )

            row = await cursor.fetchone()

            if row is None:
                return None

            await db.execute(
                "UPDATE cache_entries SET last_accessed = ? WHERE cache_key = ?",
                (now, make_key(url)),
            )
            await db.commit()

            return CacheEntry(
                status_code=row["status_code"],
                content_type=row["content_type"],
                body=bytes(row["body"]),
                fresh=row["expires_at"] > now,
            )
        finally:
            await db.close()

    async def set(
        self,
        url: str,
        status_code: int,
        content_type: str,
        body: bytes,
    ) -> None:
        now = time.time()
        db = await connect()

        try:
            await db.execute(
                """INSERT INTO cache_entries
                   (cache_key, url, status_code, content_type, body,
                    created_at, expires_at, stale_until, last_accessed)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(cache_key) DO UPDATE SET
                     url=excluded.url,
                     status_code=excluded.status_code,
                     content_type=excluded.content_type,
                     body=excluded.body,
                     created_at=excluded.created_at,
                     expires_at=excluded.expires_at,
                     stale_until=excluded.stale_until,
                     last_accessed=excluded.last_accessed""",
                (
                    make_key(url), url, status_code, content_type, body,
                    now,
                    now + settings.cache_ttl_seconds,
                    now + settings.cache_ttl_seconds + settings.stale_ttl_seconds,
                    now,
                ),
            )

            await db.execute(
                "DELETE FROM cache_entries WHERE stale_until <= ?",
                (now,),
            )

            await db.execute(
                """DELETE FROM cache_entries WHERE cache_key IN (
                     SELECT cache_key FROM cache_entries
                     ORDER BY last_accessed DESC LIMIT -1 OFFSET ?
                   )""",
                (settings.max_cache_entries,),
            )

            await db.commit()
        finally:
            await db.close()

    async def delete(self, url: str) -> bool:
        db = await connect()

        try:
            cursor = await db.execute(
                "DELETE FROM cache_entries WHERE cache_key = ?",
                (make_key(url),),
            )
            await db.commit()
            return cursor.rowcount > 0
        finally:
            await db.close()
