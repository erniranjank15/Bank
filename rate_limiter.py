import os
import time
import asyncio
from datetime import datetime, timezone
from collections import defaultdict, deque
from typing import Dict, Optional, Set, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


def get_client_ip(request: Request) -> str:
    """
    Extracts the client's real IP address.
    Prioritizes X-Forwarded-For (standard for reverse proxies like Render, Nginx, Cloudflare)
    and falls back to request.client.host.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        # X-Forwarded-For can contain comma-separated client and proxy IPs;
        # the first non-empty IP is the original client.
        client_ip = forwarded.split(",")[0].strip()
        if client_ip:
            return client_ip

    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()

    if request.client and request.client.host:
        return request.client.host

    return "127.0.0.1"


class RateLimiter:
    """
    Sliding window in-memory rate limiter.
    Maintains timestamp history of requests per IP with periodic memory cleanup.
    """

    def __init__(
        self,
        default_limit: int = 60,
        default_window_seconds: int = 60,
        custom_route_limits: Optional[Dict[str, Tuple[int, int]]] = None,
        exempt_paths: Optional[Set[str]] = None,
        cleanup_interval_seconds: int = 300,
    ):
        """
        :param default_limit: Maximum requests allowed in the window for standard routes.
        :param default_window_seconds: Time window in seconds (default 60s).
        :param custom_route_limits: Custom limits for sensitive paths, e.g. {"/login": (10, 60), "/forgot-password/request-otp": (5, 60)}.
        :param exempt_paths: Paths exempt from rate limiting (e.g. docs, openapi).
        :param cleanup_interval_seconds: How often to purge inactive client entries from memory.
        """
        self.default_limit = default_limit
        self.default_window_seconds = default_window_seconds
        self.custom_route_limits = custom_route_limits or {}
        self.exempt_paths = exempt_paths or {"/docs", "/redoc", "/openapi.json", "/favicon.ico"}
        self.cleanup_interval_seconds = cleanup_interval_seconds

        # Map: client_ip -> deque of timestamps
        self.records: Dict[str, deque] = defaultdict(deque)
        self.last_cleanup = time.time()
        self._lock = asyncio.Lock()

    def get_route_limit(self, path: str) -> Tuple[int, int]:
        """Returns (max_requests, window_seconds) for a specific path."""
        for route_prefix, limit_config in self.custom_route_limits.items():
            if path == route_prefix or path.startswith(route_prefix):
                return limit_config
        return (self.default_limit, self.default_window_seconds)

    def is_exempt(self, path: str) -> bool:
        """Checks if the request path is exempt from rate limiting."""
        return path in self.exempt_paths

    def _cleanup_stale_records(self, now: float) -> None:
        """Evicts IPs that have had no requests within the default window."""
        max_window = max(
            [self.default_window_seconds] + [win for _, win in self.custom_route_limits.values()]
        )
        threshold = now - max_window
        stale_ips = [ip for ip, timestamps in self.records.items() if not timestamps or timestamps[-1] < threshold]
        for ip in stale_ips:
            del self.records[ip]
        self.last_cleanup = now

    async def check_rate_limit(
        self, request: Request
    ) -> Tuple[bool, int, int, int, Optional[int]]:
        """
        Evaluates the rate limit for an incoming request.
        
        Returns:
            (allowed: bool, max_requests: int, remaining: int, reset_time_epoch: int, retry_after: Optional[int])
        """
        path = request.url.path

        if self.is_exempt(path):
            return True, self.default_limit, self.default_limit, int(time.time()), None

        ip = get_client_ip(request)
        max_requests, window_seconds = self.get_route_limit(path)
        # Unique key combines IP and route pattern if custom limits are set
        bucket_key = f"{ip}:{path}" if path in self.custom_route_limits else ip

        now = time.time()

        async with self._lock:
            # Periodic cleanup of stale client records
            if now - self.last_cleanup > self.cleanup_interval_seconds:
                self._cleanup_stale_records(now)

            history = self.records[bucket_key]

            # Evict timestamps outside the sliding window
            cutoff = now - window_seconds
            while history and history[0] <= cutoff:
                history.popleft()

            # Check if limit exceeded
            if len(history) >= max_requests:
                oldest_timestamp = history[0]
                retry_after = max(1, int(window_seconds - (now - oldest_timestamp)))
                reset_time_epoch = int(oldest_timestamp + window_seconds)
                return False, max_requests, 0, reset_time_epoch, retry_after

            # Within limit: record this request
            history.append(now)
            remaining = max(0, max_requests - len(history))
            reset_time_epoch = int(history[0] + window_seconds)
            return True, max_requests, remaining, reset_time_epoch, None


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    FastAPI / Starlette middleware that enforces rate limiting across ALL routes
    and returns a structured, RFC-compliant 429 response when limits are exceeded.
    """

    def __init__(self, app, limiter: Optional[RateLimiter] = None):
        super().__init__(app)
        if limiter is None:
            # Fallback to env or default
            default_limit = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))
            limiter = RateLimiter(
                default_limit=default_limit,
                default_window_seconds=60,
                custom_route_limits={
                    "/login": (5, 60),  # Stricter: 15 login attempts per minute
                    "/forgot-password/request-otp": (2, 60),  # Stricter: 5 OTP requests per minute
                },
            )
        self.limiter = limiter

    async def dispatch(self, request: Request, call_next) -> Response:
        allowed, max_requests, remaining, reset_epoch, retry_after = (
            await self.limiter.check_rate_limit(request)
        )

        if not allowed:
            # Format RFC-3339 reset timestamp
            reset_iso = datetime.fromtimestamp(reset_epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

            return JSONResponse(
                status_code=429,
                content={
                    "status": "error",
                    "error": "Too Many Requests",
                    "message": (
                        f"Rate limit exceeded. You have made too many requests. "
                        f"Please try again in {retry_after} second(s)."
                    ),
                    "detail": f"Limit of {max_requests} requests per {self.limiter.default_window_seconds}s exceeded.",
                    "retry_after_seconds": retry_after,
                    "reset_time": reset_iso,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(max_requests),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(reset_epoch),
                },
            )

        # Process the request
        response = await call_next(request)

        # Inject standard rate limit headers on successful responses
        if not self.limiter.is_exempt(request.url.path):
            response.headers["X-RateLimit-Limit"] = str(max_requests)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-RateLimit-Reset"] = str(reset_epoch)

        return response
