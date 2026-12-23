from datetime import datetime, timedelta
from typing import Optional
from jose import jwt, JWTError
from database import get_database
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordBearer
import os

ACCESS_TOKEN_COOKIE_NAME = "access_token"

# Use environment variable for production security
SECRET_KEY = os.getenv("SECRET_KEY", "BANK_SECRET_KEY_123")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Validate SECRET_KEY is not None or empty
if not SECRET_KEY:
    raise ValueError("SECRET_KEY must be set and not empty")


def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()

    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})

    token = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return token


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login", auto_error=False)


def get_cookie_settings(request: Request) -> dict:
    """
    Returns secure cookie settings based on request protocol.
    Uses SameSite=None + Secure=True on HTTPS (required for cross-origin Netlify <-> Render),
    and SameSite=Lax + Secure=False on local HTTP development.
    """
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    is_https = proto.lower() == "https"
    return {
        "httponly": True,
        "secure": is_https,
        "samesite": "none" if is_https else "lax",
        "path": "/",
    }


def set_auth_cookie(response: Response, request: Request, token: str) -> None:
    """Stores the JWT access token in an HttpOnly cookie."""
    settings = get_cookie_settings(request)
    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        value=token,
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        **settings,
    )


def clear_auth_cookie(response: Response, request: Request) -> None:
    """Clears the JWT access token cookie on logout."""
    settings = get_cookie_settings(request)
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        path=settings["path"],
        secure=settings["secure"],
        samesite=settings["samesite"],
    )


def verify_access_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        username: str = payload.get("sub")
        user_id: str = payload.get("user_id")
        role: str = payload.get("role")

        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")

        return {
            "username": username,
            "user_id": user_id,
            "role": role
        }

    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired or invalid"
        )


async def get_current_user(
    request: Request,
    header_token: Optional[str] = Depends(oauth2_scheme),
):
    # Prefer HttpOnly cookie; fall back to Authorization: Bearer header (e.g., Swagger UI)
    token = request.cookies.get(ACCESS_TOKEN_COOKIE_NAME) or header_token
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if token.startswith("Bearer "):
        token = token[len("Bearer "):].strip()

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        user_id = payload.get("user_id")
        role = payload.get("role")

        if username is None or user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")

        return {
            "username": username,
            "user_id": int(user_id),
            "role": role,
        }
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired or invalid",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def admin_only(current_user=Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403, 
            detail="Admin access required"
        )
    return current_user


async def user_or_admin(current_user=Depends(get_current_user)):
    if current_user["role"] not in ["user", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied")
    return current_user


async def user_only(current_user=Depends(get_current_user)):
    if current_user["role"] != "user":
        raise HTTPException(
            status_code=403, 
            detail="User access required"
        )
    return current_user