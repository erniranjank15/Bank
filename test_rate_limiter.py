import time
import pytest
from fastapi import FastAPI, APIRouter
from fastapi.testclient import TestClient

from rate_limiter import RateLimiter, RateLimitMiddleware, get_client_ip


def test_get_client_ip_forwarded_for():
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware)

    @app.get("/ip-check")
    def ip_check():
        return {"ok": True}

    client = TestClient(app)
    # Test single IP in X-Forwarded-For
    res = client.get("/ip-check", headers={"x-forwarded-for": "203.0.113.195"})
    assert res.status_code == 200

    # Test multi-proxy IP in X-Forwarded-For (client, proxy1, proxy2)
    res2 = client.get(
        "/ip-check",
        headers={"x-forwarded-for": "198.51.100.10, 192.168.1.1, 10.0.0.1"},
    )
    assert res2.status_code == 200


def test_rate_limiter_blocks_after_limit():
    app = FastAPI()
    limiter = RateLimiter(default_limit=3, default_window_seconds=60)
    app.add_middleware(RateLimitMiddleware, limiter=limiter)

    @app.get("/test-route")
    def test_route():
        return {"data": "success"}

    client = TestClient(app)

    # 1st request -> Allowed
    res1 = client.get("/test-route")
    assert res1.status_code == 200
    assert res1.headers.get("x-ratelimit-limit") == "3"
    assert res1.headers.get("x-ratelimit-remaining") == "2"

    # 2nd request -> Allowed
    res2 = client.get("/test-route")
    assert res2.status_code == 200
    assert res2.headers.get("x-ratelimit-remaining") == "1"

    # 3rd request -> Allowed (0 remaining)
    res3 = client.get("/test-route")
    assert res3.status_code == 200
    assert res3.headers.get("x-ratelimit-remaining") == "0"

    # 4th request -> Blocked with 429
    res4 = client.get("/test-route")
    assert res4.status_code == 429

    # Validate response headers
    assert "retry-after" in res4.headers
    assert res4.headers.get("x-ratelimit-limit") == "3"
    assert res4.headers.get("x-ratelimit-remaining") == "0"
    assert "x-ratelimit-reset" in res4.headers

    # Validate error message structure
    body = res4.json()
    assert body["status"] == "error"
    assert body["error"] == "Too Many Requests"
    assert "Rate limit exceeded" in body["message"]
    assert "Limit of 3 requests" in body["detail"]
    assert isinstance(body["retry_after_seconds"], int)
    assert body["retry_after_seconds"] > 0
    assert "reset_time" in body


def test_rate_limiter_on_included_routers():
    """Verify that APIRouter endpoints are properly rate limited."""
    app = FastAPI()
    limiter = RateLimiter(default_limit=2, default_window_seconds=60)
    app.add_middleware(RateLimitMiddleware, limiter=limiter)

    accounts_router = APIRouter(prefix="/accounts")

    @accounts_router.get("/")
    def get_accounts():
        return [{"id": 1}]

    app.include_router(accounts_router)

    client = TestClient(app)

    assert client.get("/accounts/").status_code == 200
    assert client.get("/accounts/").status_code == 200

    # 3rd request should hit rate limit
    res = client.get("/accounts/")
    assert res.status_code == 429
    body = res.json()
    assert body["error"] == "Too Many Requests"
    assert body["status"] == "error"


def test_different_ips_have_independent_limits():
    """Ensure rate limits are tracked per client IP."""
    app = FastAPI()
    limiter = RateLimiter(default_limit=2, default_window_seconds=60)
    app.add_middleware(RateLimitMiddleware, limiter=limiter)

    @app.get("/ping")
    def ping():
        return {"ping": "pong"}

    client = TestClient(app)

    # IP 1 uses all 2 requests
    assert client.get("/ping", headers={"x-forwarded-for": "1.1.1.1"}).status_code == 200
    assert client.get("/ping", headers={"x-forwarded-for": "1.1.1.1"}).status_code == 200
    assert client.get("/ping", headers={"x-forwarded-for": "1.1.1.1"}).status_code == 429

    # IP 2 should still be allowed
    assert client.get("/ping", headers={"x-forwarded-for": "2.2.2.2"}).status_code == 200
    assert client.get("/ping", headers={"x-forwarded-for": "2.2.2.2"}).status_code == 200
    assert client.get("/ping", headers={"x-forwarded-for": "2.2.2.2"}).status_code == 429


def test_exempt_paths():
    """Verify docs and openapi are exempt from rate limiting."""
    app = FastAPI()
    limiter = RateLimiter(default_limit=1, default_window_seconds=60)
    app.add_middleware(RateLimitMiddleware, limiter=limiter)

    @app.get("/docs")
    def docs():
        return {"docs": True}

    client = TestClient(app)
    # Even with limit=1, exempt path allows unlimited requests
    assert client.get("/docs").status_code == 200
    assert client.get("/docs").status_code == 200
    assert client.get("/docs").status_code == 200


def test_main_app_integration():
    """Test the actual main app instance has RateLimitMiddleware active."""
    from main import app as main_app

    # Verify RateLimitMiddleware is in the middleware stack
    middleware_types = [m.cls.__name__ for m in main_app.user_middleware]
    assert "RateLimitMiddleware" in middleware_types


if __name__ == "__main__":
    pytest.main(["-v", __file__])
