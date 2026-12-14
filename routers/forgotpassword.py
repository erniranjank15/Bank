import re
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, status

from models import Users, PasswordResetOTP
from schemas import ForgotPasswordRequest, VerifyOTPRequest, ResetPasswordRequest
from security import get_password_hash
from service.emailService import send_email
from service.emailTemplates import render_otp_email

router = APIRouter(prefix="/forgot-password", tags=["Forgot Password"])

OTP_EXPIRY_MINUTES = 10


# ── 1. Request OTP ──────────────────────────────────────────────────────────────

@router.post("/request-otp", status_code=status.HTTP_200_OK)
async def request_otp(request: ForgotPasswordRequest):
    """
    Step 1 – Send a 6-digit OTP to the user's registered email.
    Always returns a generic success message to prevent email enumeration.
    """
    user = await Users.find_one(Users.email == request.email)

    if user:
        # Delete any previously pending OTPs for this email (prevent spam)
        await PasswordResetOTP.find(PasswordResetOTP.email == request.email).delete()

        # Generate a cryptographically secure 6-digit OTP
        otp_code = str(secrets.randbelow(900000) + 100000)  # 100000 – 999999

        otp_record = PasswordResetOTP(
            email=request.email,
            otp=otp_code,
            expires_at=datetime.utcnow() + timedelta(minutes=OTP_EXPIRY_MINUTES),
        )
        await otp_record.insert()

        # Build HTML email using shared NK Bank template
        email_body = render_otp_email(
            username=user.username,
            otp_code=otp_code,
            expiry_minutes=OTP_EXPIRY_MINUTES,
        )

        await send_email(
            recipient=request.email,
            subject="NK Bank – Your Password Reset OTP",
            body=email_body,
        )

    # Always return the same message regardless of whether the email exists
    return {"message": "If this email is registered, an OTP has been sent to it."}


# ── 2. Verify OTP ───────────────────────────────────────────────────────────────

@router.post("/verify-otp", status_code=status.HTTP_200_OK)
async def verify_otp(request: VerifyOTPRequest):
    """
    Step 2 – Verify that the OTP is correct and has not expired or been used.
    Does NOT mark the OTP as used (that happens at reset step).
    """
    otp_record = await PasswordResetOTP.find_one(
        PasswordResetOTP.email == request.email,
        PasswordResetOTP.otp == request.otp,
    )

    if not otp_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OTP.",
        )

    if otp_record.is_used:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This OTP has already been used.",
        )

    if datetime.utcnow() > otp_record.expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired. Please request a new one.",
        )

    return {"message": "OTP verified successfully. You may now reset your password."}


# ── 3. Reset Password ──────────────────────────────────────────────────────────

@router.post("/reset-password", status_code=status.HTTP_200_OK)
async def reset_password(request: ResetPasswordRequest):
    """
    Step 3 – Reset the user's password after OTP re-validation.
    Marks the OTP as used so it cannot be replayed.
    """
    otp_record = await PasswordResetOTP.find_one(
        PasswordResetOTP.email == request.email,
        PasswordResetOTP.otp == request.otp,
    )

    if not otp_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OTP.",
        )

    if otp_record.is_used:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This OTP has already been used.",
        )

    if datetime.utcnow() > otp_record.expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired. Please request a new one.",
        )

    # Find the user (exact or case-insensitive email match)
    user = await Users.find_one(Users.email == request.email)
    if not user:
        user = await Users.find_one(
            {"email": {"$regex": f"^{re.escape(request.email)}$", "$options": "i"}}
        )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    # Atomically update hashed_password in MongoDB
    new_hash = get_password_hash(request.new_password)
    await user.set({Users.hashed_password: new_hash})

    # Invalidate the OTP so it cannot be reused
    await otp_record.set({PasswordResetOTP.is_used: True})

    return {"message": "Password reset successfully. You can now log in with your new password."}
