from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from datetime import datetime


class CreateAccount(BaseModel):
    acc_holder_name: str
    acc_holder_address: str
    dob: str
    gender: str
    acc_type: str
    balance: float = 100.0
    ifsc_code: int = 123456
    branch: str = "Main Branch"


class ShowAccount(BaseModel):
    acc_no: int  # Sequential ID like 1, 2, 3...
    acc_holder_name: str
    acc_holder_address: str
    dob: str
    gender: str
    acc_type: str
    balance: float
    ifsc_code: int
    branch: str
    created_at: datetime
    user_id: int  # Sequential user ID


class UpdateAccountbyUser(BaseModel):
    acc_holder_name: Optional[str] = None
    dob: Optional[str] = None
    gender: Optional[str] = None
    acc_holder_address: Optional[str] = None       
    balance: Optional[float] = None


class UpdateAccountbyAdmin(BaseModel):
    acc_holder_name: Optional[str] = None
    dob: Optional[str] = None
    gender: Optional[str] = None
    acc_holder_address: Optional[str] = None       
    balance: Optional[float] = None
    acc_type: Optional[str] = None


class CreateUser(BaseModel):
    username: str
    email: EmailStr
    mob_no: int
    hashed_password: str
    role: str = "user"


class ShowUser(BaseModel):
    user_id: int  # Sequential ID like 1, 2, 3...
    username: str
    email: EmailStr
    mob_no: int
    role: str 
    created_at: datetime
    accounts: List[ShowAccount] = []


class ShowUserProfile(BaseModel):
    """Extended user profile with summary information"""
    user_id: int  # Sequential ID like 1, 2, 3...
    username: str
    email: EmailStr
    mob_no: int
    role: str 
    created_at: datetime
    accounts: List[ShowAccount] = []
    total_balance: Optional[float] = 0.0
    total_accounts: Optional[int] = 0


class Token(BaseModel):
    access_token: str
    token_type: str


# ── Forgot Password / OTP schemas ──────────────────────────────────────────────

class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class VerifyOTPRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6)


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=6)


# ── Transaction History & Transfer schemas ────────────────────────────────────

class ShowTransaction(BaseModel):
    transaction_id: int
    acc_no: int
    user_id: int
    transaction_type: str
    amount: float
    balance_before: float
    balance_after: float
    description: str
    reference_acc_no: Optional[int] = None
    created_at: datetime


class TransferRequest(BaseModel):
    to_acc_no: int
    amount: float = Field(..., gt=0)
    description: Optional[str] = "Fund Transfer"


# ── Savings Interest schemas ──────────────────────────────────────────────────

class InterestApplyRequest(BaseModel):
    months: int = Field(default=1, ge=1, le=120)
    annual_rate: Optional[float] = Field(default=None, gt=0, le=50)


# ── Loan Account schemas ──────────────────────────────────────────────────────

class LoanApplyRequest(BaseModel):
    acc_no: int
    loan_type: str = Field(default="personal")
    principal_amount: float = Field(..., gt=0)
    tenure_months: int = Field(..., ge=1, le=360)
    annual_interest_rate: Optional[float] = Field(default=None, gt=0, le=50)


class LoanRepayRequest(BaseModel):
    amount: Optional[float] = Field(default=None, gt=0)


class ShowLoan(BaseModel):
    loan_id: int
    user_id: int
    acc_no: int
    loan_type: str
    principal_amount: float
    annual_interest_rate: float
    tenure_months: int
    emi_amount: float
    total_interest: float
    total_payable: float
    amount_paid: float
    remaining_balance: float
    status: str
    created_at: datetime
    approved_at: Optional[datetime] = None
