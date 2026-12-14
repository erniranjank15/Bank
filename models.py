from beanie import Document
from pydantic import Field, EmailStr
from typing import Optional
from datetime import datetime
from pymongo import IndexModel


class Counter(Document):
    """Counter collection for auto-increment IDs"""
    collection_name: str = Field(..., unique=True)
    sequence_value: int = Field(default=0)
    
    class Settings:
        name = "counters"


class Users(Document):
    user_id: int = Field(..., unique=True)  # Auto-increment ID
    username: str = Field(..., unique=True)
    hashed_password: str
    email: EmailStr = Field(..., unique=True)
    mob_no: int = Field(..., unique=True)
    role: str = Field(default="user")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "users"
        indexes = [
            IndexModel("user_id", unique=True),
            IndexModel("username", unique=True),
            IndexModel("email", unique=True),
            IndexModel("mob_no", unique=True),
        ]
    
    @classmethod
    async def get_next_id(cls) -> int:
        """Get next auto-increment ID - simplified and reliable"""
        try:
            # Simple approach: find the highest existing ID and add 1
            last_user = await cls.find().sort([("user_id", -1)]).limit(1).to_list()
            
            if last_user:
                return last_user[0].user_id + 1
            else:
                return 1
                
        except Exception as e:
            # If all else fails, use timestamp-based ID
            import time
            fallback_id = int(str(int(time.time()))[-6:])  # Last 6 digits of timestamp
            print(f"Using timestamp fallback ID: {fallback_id}")
            return fallback_id


class Accounts(Document):
    acc_no: int = Field(..., unique=True)  # Auto-increment ID
    acc_holder_name: str
    acc_holder_address: str
    dob: str
    gender: str
    acc_type: str
    balance: float = Field(default=100.0)
    ifsc_code: int = Field(default=123456)
    branch: str = Field(default="Main Branch")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Reference to user using user_id instead of ObjectId
    user_id: int
    
    class Settings:
        name = "accounts"
        indexes = [
            IndexModel("acc_no", unique=True),
            IndexModel("user_id"),
        ]
    
    @classmethod
    async def get_next_id(cls) -> int:
        """Get next auto-increment ID - simplified and reliable"""
        try:
            # Simple approach: find the highest existing ID and add 1
            last_account = await cls.find().sort([("acc_no", -1)]).limit(1).to_list()
            
            if last_account:
                return last_account[0].acc_no + 1
            else:
                return 1
                
        except Exception as e:
            # If all else fails, use timestamp-based ID
            import time
            fallback_id = int(str(int(time.time()))[-6:])  # Last 6 digits of timestamp
            print(f"Using timestamp fallback ID: {fallback_id}")
            return fallback_id
        
        
        
        

class PasswordResetOTP(Document):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6)
    expires_at: datetime
    is_used: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "password_reset_otps"
        indexes = [
            IndexModel("email"),
            IndexModel("otp"),
        ]


class Transactions(Document):
    """Ledger of all account transactions"""
    transaction_id: int = Field(..., unique=True)
    acc_no: int
    user_id: int
    transaction_type: str  # deposit, withdrawal, transfer_in, transfer_out, interest_credit, loan_disbursement, loan_repayment
    amount: float
    balance_before: float
    balance_after: float
    description: str = ""
    reference_acc_no: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "transactions"
        indexes = [
            IndexModel("transaction_id", unique=True),
            IndexModel("acc_no"),
            IndexModel("user_id"),
            IndexModel("created_at"),
        ]

    @classmethod
    async def get_next_id(cls) -> int:
        try:
            last_tx = await cls.find().sort([("transaction_id", -1)]).limit(1).to_list()
            return (last_tx[0].transaction_id + 1) if last_tx else 1
        except Exception:
            import time
            return int(str(int(time.time()))[-6:])


class Loans(Document):
    """Loan accounts and repayment tracking"""
    loan_id: int = Field(..., unique=True)
    user_id: int
    acc_no: int
    loan_type: str  # personal, home, education, vehicle, business
    principal_amount: float
    annual_interest_rate: float
    tenure_months: int
    emi_amount: float
    total_interest: float
    total_payable: float
    amount_paid: float = 0.0
    remaining_balance: float
    status: str = "pending"  # pending, approved, rejected, closed
    created_at: datetime = Field(default_factory=datetime.utcnow)
    approved_at: Optional[datetime] = None

    class Settings:
        name = "loans"
        indexes = [
            IndexModel("loan_id", unique=True),
            IndexModel("user_id"),
            IndexModel("acc_no"),
            IndexModel("status"),
        ]

    @classmethod
    async def get_next_id(cls) -> int:
        try:
            last_loan = await cls.find().sort([("loan_id", -1)]).limit(1).to_list()
            return (last_loan[0].loan_id + 1) if last_loan else 1
        except Exception:
            import time
            return int(str(int(time.time()))[-6:])
