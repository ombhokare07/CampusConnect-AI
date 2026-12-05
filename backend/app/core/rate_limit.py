"""Small in-process abuse-control layer for the API.

For multi-instance cloud deployments, retain this as a defence-in-depth limit and
enforce the authoritative shared limit at the CDN/API gateway. The deployment
guide documents that requirement explicitly.
"""

from collections import defaultdict, deque
from time import monotonic

from fastapi import Request
from starlette.responses import JSONResponse

from app.core.config import settings


class InMemoryRateLimiter:
    def __init__(self) -> None:
        self._visits: dict[str, deque[float]] = defaultdict(deque)

    def _client_key(self, request: Request) -> str:
        if settings.TRUST_PROXY_HEADERS:
            forwarded = request.headers.get("x-forwarded-for", "")
            if forwarded:
                return forwarded.split(",", 1)[0].strip()
        return request.client.host if request.client else "unknown"

    async def __call__(self, request: Request, call_next):
        if not request.url.path.startswith(settings.API_V1_PREFIX) or request.url.path.endswith("/health"):
            return await call_next(request)

        now = monotonic()
        window = settings.RATE_LIMIT_WINDOW_SECONDS
        visits = self._visits[self._client_key(request)]
        while visits and visits[0] <= now - window:
            visits.popleft()
        if len(visits) >= settings.RATE_LIMIT_REQUESTS:
            retry_after = max(1, int(window - (now - visits[0])))
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please retry shortly."},
                headers={"Retry-After": str(retry_after)},
            )
        visits.append(now)
        return await call_next(request)


rate_limiter = InMemoryRateLimiter()
