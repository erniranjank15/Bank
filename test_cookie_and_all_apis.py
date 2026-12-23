from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from auth import ACCESS_TOKEN_COOKIE_NAME, create_access_token
from main import app
from security import get_password_hash


def test_openapi_schema_and_all_routes_valid():
    schema = app.openapi()
    paths = set(schema["paths"].keys())
    expected_paths = {
        "/",
        "/health",
        "/login",
        "/logout",
        "/auth/me",
        "/users/",
        "/users/profile",
        "/users/{user_id}",
        "/accounts/",
        "/accounts/{id}",
        "/accounts/{id}/deposit",
        "/accounts/{id}/withdraw",
        "/accounts/{id}/interest/preview",
        "/accounts/{id}/interest/apply",
        "/accounts/interest/apply-all",
        "/transactions/",
        "/transactions/my",
        "/transactions/account/{acc_no}",
        "/transactions/transfer/{from_acc_no}",
        "/loans/",
        "/loans/calculate",
        "/loans/apply",
        "/loans/my",
        "/loans/{loan_id}",
        "/loans/{loan_id}/approve",
        "/loans/{loan_id}/reject",
        "/loans/{loan_id}/repay",
        "/forgot-password/request-otp",
        "/forgot-password/verify-otp",
        "/forgot-password/reset-password",
    }
    missing = expected_paths - paths
    assert not missing, f"Missing routes in OpenAPI: {missing}"


def test_root_and_health():
    client = TestClient(app)
    r1 = client.get("/")
    assert r1.status_code == 200
    assert r1.json()["status"] == "running"

    r2 = client.get("/health")
    assert r2.status_code == 200
    assert r2.json()["status"] == "healthy"


def test_protected_routes_require_auth():
    client = TestClient(app)
    for method, url in [
        ("GET", "/auth/me"),
        ("GET", "/users/profile"),
        ("GET", "/accounts/"),
        ("GET", "/transactions/my"),
        ("GET", "/loans/my"),
    ]:
        res = client.request(method, url)
        assert res.status_code == 401, f"{method} {url} should require auth, got {res.status_code}"


def test_login_sets_httponly_cookie_and_logout_clears_it():
    fake_user = SimpleNamespace(
        username="datta",
        user_id=10,
        role="user",
        email="datta@example.com",
        hashed_password=get_password_hash("Secret123!"),
    )

    client = TestClient(app)
    with patch("main.Users.find_one", new=AsyncMock(return_value=fake_user)):
        res = client.post("/login", data={"username": "datta", "password": "Secret123!"})

    assert res.status_code == 200
    assert res.json()["token_type"] == "bearer"
    assert ACCESS_TOKEN_COOKIE_NAME in res.cookies

    set_cookie_header = res.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie_header
    assert "samesite=lax" in set_cookie_header

    # Subsequent request using ONLY the cookie (no Authorization header)
    me_res = client.get("/auth/me")
    assert me_res.status_code == 200
    assert me_res.json() == {"username": "datta", "user_id": 10, "role": "user"}

    # Logout clears cookie
    out_res = client.post("/logout")
    assert out_res.status_code == 200
    assert out_res.json()["message"] == "Logged out successfully"

    # After logout, /auth/me must fail with 401
    me_after = client.get("/auth/me")
    assert me_after.status_code == 401


def test_https_proxy_sets_samesite_none_secure_cookie():
    fake_user = SimpleNamespace(
        username="datta",
        user_id=10,
        role="user",
        email="datta@example.com",
        hashed_password=get_password_hash("Secret123!"),
    )

    client = TestClient(app)
    with patch("main.Users.find_one", new=AsyncMock(return_value=fake_user)):
        res = client.post(
            "/login",
            data={"username": "datta", "password": "Secret123!"},
            headers={"x-forwarded-proto": "https"},
        )

    assert res.status_code == 200
    set_cookie_header = res.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie_header
    assert "secure" in set_cookie_header
    assert "samesite=none" in set_cookie_header


def test_bearer_header_still_works_for_swagger():
    token = create_access_token({"sub": "admin1", "user_id": 1, "role": "admin"})
    client = TestClient(app)
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json() == {"username": "admin1", "user_id": 1, "role": "admin"}


def test_role_guards_and_api_wiring_with_cookies():
    user_token = create_access_token({"sub": "u1", "user_id": 2, "role": "user"})
    admin_token = create_access_token({"sub": "admin", "user_id": 1, "role": "admin"})

    user_client = TestClient(app)
    user_client.cookies.set(ACCESS_TOKEN_COOKIE_NAME, user_token)

    admin_client = TestClient(app)
    admin_client.cookies.set(ACCESS_TOKEN_COOKIE_NAME, admin_token)

    # Admin-only routes must reject normal user cookie with 403
    assert user_client.get("/accounts/").status_code == 403
    assert user_client.get("/transactions/").status_code == 403
    assert user_client.get("/loans/").status_code == 403
    assert user_client.post("/loans/1/approve").status_code == 403
    assert user_client.post("/accounts/interest/apply-all", json={"months": 1}).status_code == 403

    # User-accessible endpoints work with cookie
    with patch("routers.transactions.tx_repo.get_user_transactions", new=AsyncMock(return_value=[])):
        assert user_client.get("/transactions/my").status_code == 200

    with patch("routers.loans.loans_repo.get_user_loans", new=AsyncMock(return_value=[])):
        assert user_client.get("/loans/my").status_code == 200

    with patch(
        "routers.accounts.accounts_repo.preview_savings_interest",
        new=AsyncMock(return_value={"account_no": 1, "estimated_interest": 33.33}),
    ):
        res_prev = user_client.get("/accounts/1/interest/preview?months=1")
        assert res_prev.status_code == 200
        assert res_prev.json()["estimated_interest"] == 33.33

    # Admin-accessible endpoints work with admin cookie
    with patch("routers.accounts.accounts_repo.get_all", new=AsyncMock(return_value=[])):
        assert admin_client.get("/accounts/").status_code == 200

    with patch(
        "routers.loans.loans_repo.approve_loan",
        new=AsyncMock(return_value={"success": True, "message": "Approved"}),
    ):
        assert admin_client.post("/loans/1/approve").status_code == 200
