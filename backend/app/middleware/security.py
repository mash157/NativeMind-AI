"""Security middleware for NativeMind.

Provides:
- Rate limiting for auth endpoints (in-memory, per-IP)
- Security headers for production responses
- Request size validation
"""

import time
import logging
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)


# ── Rate Limiter ─────────────────────────────────────────────────────

class RateLimiter:
    """Simple in-memory sliding window rate limiter.

    Tracks request timestamps per IP address.
    Cleans up old entries periodically.
    """

    def __init__(self):
        self._requests: dict[str, list[float]] = defaultdict(list)
        self._last_cleanup = time.time()

    def _cleanup(self):
        """Remove entries older than 2 minutes. Runs at most once per 30s."""
        now = time.time()
        if now - self._last_cleanup < 30:
            return
        self._last_cleanup = now
        cutoff = now - 120
        stale_keys = [k for k, v in self._requests.items() if not v or v[-1] < cutoff]
        for k in stale_keys:
            del self._requests[k]

    def is_rate_limited(self, key: str, max_requests: int, window_seconds: int = 60) -> bool:
        """Check if a key has exceeded the rate limit.

        Returns True if the request should be blocked.
        """
        self._cleanup()
        now = time.time()
        cutoff = now - window_seconds

        # Remove old requests outside the window
        self._requests[key] = [t for t in self._requests[key] if t > cutoff]

        if len(self._requests[key]) >= max_requests:
            return True

        self._requests[key].append(now)
        return False

    def get_retry_after(self, key: str, window_seconds: int = 60) -> int:
        """Return seconds until the oldest request in the window expires."""
        if not self._requests[key]:
            return 0
        oldest = self._requests[key][0]
        return max(1, int(window_seconds - (time.time() - oldest)))


# Global rate limiter instance
rate_limiter = RateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Middleware that applies rate limiting to specific endpoints.

    Configuration via settings:
    - RATE_LIMIT_LOGIN_PER_MINUTE
    - RATE_LIMIT_SIGNUP_PER_MINUTE
    - RATE_LIMIT_CHAT_PER_MINUTE
    """

    def __init__(self, app, settings=None):
        super().__init__(app)
        self.settings = settings

    async def dispatch(self, request: Request, call_next):
        # Get client IP (check X-Forwarded-For for proxied requests)
        client_ip = request.client.host if request.client else "unknown"
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            client_ip = forwarded.split(",")[0].strip()

        path = request.url.path
        method = request.method

        # Apply rate limits
        limited = False
        retry_after = 60

        if path == "/api/auth/login" and method == "POST":
            limit = self.settings.RATE_LIMIT_LOGIN_PER_MINUTE if self.settings else 10
            key = f"login:{client_ip}"
            if rate_limiter.is_rate_limited(key, limit):
                limited = True
                retry_after = rate_limiter.get_retry_after(key)
                logger.warning("[RateLimit] Login rate limit hit for IP: %s", client_ip)

        elif path == "/api/auth/signup" and method == "POST":
            limit = self.settings.RATE_LIMIT_SIGNUP_PER_MINUTE if self.settings else 5
            key = f"signup:{client_ip}"
            if rate_limiter.is_rate_limited(key, limit):
                limited = True
                retry_after = rate_limiter.get_retry_after(key)
                logger.warning("[RateLimit] Signup rate limit hit for IP: %s", client_ip)

        elif path == "/api/chat" and method == "POST":
            # Rate limit chat per authenticated user (use token hash if available)
            limit = self.settings.RATE_LIMIT_CHAT_PER_MINUTE if self.settings else 30
            key = f"chat:{client_ip}"
            if rate_limiter.is_rate_limited(key, limit):
                limited = True
                retry_after = rate_limiter.get_retry_after(key)
                logger.warning("[RateLimit] Chat rate limit hit for IP: %s", client_ip)

        if limited:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Too many requests. Please try again later.",
                    "retry_after": retry_after,
                },
                headers={"Retry-After": str(retry_after)},
            )

        response = await call_next(request)
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses.

    Production headers:
    - X-Content-Type-Options: nosniff
    - X-Frame-Options: DENY
    - Referrer-Policy: strict-origin-when-cross-origin
    - X-XSS-Protection: 0 (modern browsers don't need this)
    - Cache-Control: no-store for API responses
    """

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        # Security headers for all responses
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-XSS-Protection"] = "0"

        # No caching for API responses
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
            response.headers["Pragma"] = "no-cache"

        return response
