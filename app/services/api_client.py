
import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException

from app.config import settings


class UpstreamClient:
    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None
        self._semaphore: asyncio.Semaphore | None = None

    async def start(self) -> None:
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.upstream_timeout_seconds),
            follow_redirects=False,
            limits=httpx.Limits(
                max_connections=100,
                max_keepalive_connections=20,
            ),
        )
        self._semaphore = asyncio.Semaphore(
            settings.max_concurrent_upstream_requests
        )

    async def validate_url(self, url: str) -> None:
        parsed = urlparse(url)

        if parsed.scheme != "https" or not parsed.hostname:
            raise HTTPException(400, "Only HTTPS URLs are accepted.")

        host = parsed.hostname.lower()

        if host not in settings.allowed_host_set:
            raise HTTPException(403, "This upstream host is not allowed.")

        try:
            addresses = await asyncio.get_running_loop().getaddrinfo(
                host, 443, type=socket.SOCK_STREAM
            )
        except OSError:
            raise HTTPException(502, "Could not resolve upstream host.")

        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])

            if not ip.is_global:
                raise HTTPException(
                    403, "Upstream host resolved to a non-public address."
                )

    async def get(self, url: str) -> tuple[int, str, bytes]:
        if self._client is None or self._semaphore is None:
            raise RuntimeError("Upstream client has not been started.")

        await self.validate_url(url)

        async with self._semaphore:
            response = await self._client.get(url)

        if response.status_code >= 500:
            raise HTTPException(
                502, "Upstream service returned a server error."
            )

        return (
            response.status_code,
            response.headers.get(
                "content-type", "application/octet-stream"
            ),
            response.content,
        )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
