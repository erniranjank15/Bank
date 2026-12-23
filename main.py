from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from datetime import timedelta
from fastapi.middleware.cors import CORSMiddleware
import os
import re

from database import init_db
from routers import accounts as accounts_router
from routers import users as users_router
from routers import forgotpassword as forgotpassword_router
from routers import transactions as transactions_router
from routers import loans as loans_router
from auth import (
    create_access_token,
    set_auth_cookie,
    clear_auth_cookie,
    get_current_user,
    ACCESS_TOKEN_EXPIRE_MINUTES,
)
from schemas import Token
from models import Users
from security import verify_password
from rate_limiter import RateLimitMiddleware, RateLimiter

from service.emailService import send_email
from service.emailTemplates import render_test_email

app = FastAPI(
    title="Bank Management System API",
    description="A comprehensive banking system with MongoDB backend",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Rate Limiter Middleware - protects all endpoints against abuse and DDoS
app.add_middleware(RateLimitMiddleware)

# CORS configuration - secure for production
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",  # Vite dev server
    "http://127.0.0.1:5173",
    "https://banknk.netlify.app",  # Your deployed frontend (no trailing slash)
    # Add more domains if needed
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,  # Restrict to specific origins for security
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
async def startup():
    await init_db()
    print("✅ Database initialized successfully")

# Include routers
app.include_router(accounts_router.router)
app.include_router(users_router.router)
app.include_router(forgotpassword_router.router)
app.include_router(transactions_router.router)
app.include_router(loans_router.router)

@app.get("/")
async def read_root():
    return {
        "message": "Welcome to Bank Management System API!",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "database": "connected"}

@app.post("/login", response_model=Token)
async def login(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    identifier = form_data.username.strip()

    # Find user by username or email (case-insensitive email fallback)
    user = await Users.find_one({"username": identifier})
    if not user:
        user = await Users.find_one(
            {"email": {"$regex": f"^{re.escape(identifier)}$", "$options": "i"}}
        )

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(
        data={
            "sub": user.username,
            "user_id": user.user_id,
            "role": user.role
        },
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    # Store JWT in HttpOnly cookie instead of relying on localStorage
    set_auth_cookie(response, request, access_token)

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


@app.post("/logout")
async def logout(request: Request, response: Response):
    """Clear the HttpOnly auth cookie."""
    clear_auth_cookie(response, request)
    return {"message": "Logged out successfully"}


@app.get("/auth/me")
async def auth_me(current_user=Depends(get_current_user)):
    """Verify current cookie/token session and return authenticated user info."""
    return current_user
    
    
@app.get("/test-email")
async def test_email():
    await send_email(
        recipient="yourgmail@gmail.com",
        subject="Bank System Test",
        body=render_test_email(),
    )
    return {"message": "Test email sent"}



import requests

@app.get("/server-ip")
def server_ip():
    ip = requests.get("https://api.ipify.org").text
    return {"ip": ip}


