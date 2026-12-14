from datetime import datetime
from typing import Optional

from fastapi import BackgroundTasks, HTTPException

from models import Accounts, Loans, Users
from repository.transactions import record_transaction
from service.emailService import send_email
from service.emailTemplates import render_loan_email

DEFAULT_LOAN_RATES = {
    "home": 8.5,
    "education": 8.0,
    "vehicle": 9.5,
    "business": 11.0,
    "personal": 12.0,
}


def calculate_emi_schedule(principal: float, annual_interest_rate: float, tenure_months: int) -> dict:
    """
    Calculates monthly EMI, total interest, and total payable using the
    standard reducing-balance EMI formula.
    """
    if principal <= 0 or tenure_months <= 0:
        raise HTTPException(status_code=400, detail="Principal and tenure must be positive")

    monthly_rate = (annual_interest_rate / 12.0) / 100.0
    if monthly_rate == 0:
        emi = principal / tenure_months
    else:
        factor = (1 + monthly_rate) ** tenure_months
        emi = principal * monthly_rate * factor / (factor - 1)

    emi = round(emi, 2)
    total_payable = round(emi * tenure_months, 2)
    total_interest = round(total_payable - principal, 2)

    return {
        "principal_amount": round(principal, 2),
        "annual_interest_rate": annual_interest_rate,
        "tenure_months": tenure_months,
        "emi_amount": emi,
        "total_interest": total_interest,
        "total_payable": total_payable,
    }


async def apply_for_loan(
    *,
    acc_no: int,
    loan_type: str,
    principal_amount: float,
    tenure_months: int,
    annual_interest_rate: Optional[float],
    current_user: dict,
):
    """Submits a new loan application linked to a user's bank account."""
    normalized_type = loan_type.strip().lower()
    if normalized_type not in DEFAULT_LOAN_RATES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid loan_type '{loan_type}'. Allowed types: {', '.join(DEFAULT_LOAN_RATES.keys())}",
        )

    account = await Accounts.find_one(Accounts.acc_no == acc_no)
    if not account:
        raise HTTPException(status_code=404, detail=f"Account with id {acc_no} not found")

    if current_user["role"] != "admin" and account.user_id != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="You can only apply for a loan on your own account")

    rate = annual_interest_rate if annual_interest_rate is not None else DEFAULT_LOAN_RATES[normalized_type]
    schedule = calculate_emi_schedule(principal_amount, rate, tenure_months)

    loan_id = await Loans.get_next_id()
    loan = Loans(
        loan_id=loan_id,
        user_id=account.user_id,
        acc_no=account.acc_no,
        loan_type=normalized_type,
        principal_amount=schedule["principal_amount"],
        annual_interest_rate=rate,
        tenure_months=tenure_months,
        emi_amount=schedule["emi_amount"],
        total_interest=schedule["total_interest"],
        total_payable=schedule["total_payable"],
        remaining_balance=schedule["total_payable"],
        status="pending",
    )
    await loan.insert()
    return loan.dict()


async def get_user_loans(user_id: int):
    loans = await Loans.find(Loans.user_id == user_id).sort([("created_at", -1)]).to_list()
    return [loan.dict() for loan in loans]


async def get_all_loans(status_filter: Optional[str] = None):
    query = Loans.find(Loans.status == status_filter) if status_filter else Loans.find_all()
    loans = await query.sort([("created_at", -1)]).to_list()
    return [loan.dict() for loan in loans]


async def get_loan_by_id(loan_id: int, current_user: dict):
    loan = await Loans.find_one(Loans.loan_id == loan_id)
    if not loan:
        raise HTTPException(status_code=404, detail=f"Loan #{loan_id} not found")

    if current_user["role"] != "admin" and loan.user_id != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied for this loan")

    return loan.dict()


async def approve_loan(loan_id: int, background_tasks: BackgroundTasks):
    """Admin: approves a pending loan and disburses principal into the linked account."""
    loan = await Loans.find_one(Loans.loan_id == loan_id)
    if not loan:
        raise HTTPException(status_code=404, detail=f"Loan #{loan_id} not found")

    if loan.status != "pending":
        raise HTTPException(status_code=400, detail=f"Loan #{loan_id} is already '{loan.status}'")

    account = await Accounts.find_one(Accounts.acc_no == loan.acc_no)
    if not account:
        raise HTTPException(status_code=404, detail=f"Linked account #{loan.acc_no} not found")

    balance_before = account.balance
    account.balance = round(account.balance + loan.principal_amount, 2)
    await account.save()

    loan.status = "approved"
    loan.approved_at = datetime.utcnow()
    await loan.save()

    await record_transaction(
        acc_no=account.acc_no,
        user_id=account.user_id,
        transaction_type="loan_disbursement",
        amount=loan.principal_amount,
        balance_before=balance_before,
        balance_after=account.balance,
        description=f"Loan #{loan.loan_id} ({loan.loan_type.capitalize()}) disbursed",
    )

    user = await Users.find_one(Users.user_id == loan.user_id)
    if user:
        background_tasks.add_task(
            send_email,
            user.email,
            f"Loan #{loan.loan_id} Approved & Disbursed",
            render_loan_email(
                event_type="disbursement",
                holder_name=account.acc_holder_name,
                loan_id=loan.loan_id,
                loan_type=loan.loan_type,
                amount=loan.principal_amount,
                remaining_balance=loan.remaining_balance,
                emi_amount=loan.emi_amount,
                annual_rate=loan.annual_interest_rate,
            ),
        )

    return {
        "success": True,
        "message": f"Loan #{loan.loan_id} approved and ₹{loan.principal_amount:,.2f} credited to account #{account.acc_no}",
        "loan": loan.dict(),
    }


async def reject_loan(loan_id: int):
    """Admin: rejects a pending loan."""
    loan = await Loans.find_one(Loans.loan_id == loan_id)
    if not loan:
        raise HTTPException(status_code=404, detail=f"Loan #{loan_id} not found")

    if loan.status != "pending":
        raise HTTPException(status_code=400, detail=f"Loan #{loan_id} is already '{loan.status}'")

    loan.status = "rejected"
    await loan.save()
    return {"success": True, "message": f"Loan #{loan.loan_id} rejected", "loan": loan.dict()}


async def repay_loan(
    *,
    loan_id: int,
    amount: Optional[float],
    current_user: dict,
    background_tasks: BackgroundTasks,
):
    """Repays an approved loan (defaults to 1 EMI or custom amount) from the linked account."""
    loan = await Loans.find_one(Loans.loan_id == loan_id)
    if not loan:
        raise HTTPException(status_code=404, detail=f"Loan #{loan_id} not found")

    if current_user["role"] != "admin" and loan.user_id != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied for this loan")

    if loan.status != "approved":
        raise HTTPException(status_code=400, detail=f"Only approved loans can be repaid (current status: '{loan.status}')")

    pay_amount = round(amount if amount is not None else loan.emi_amount, 2)
    if pay_amount <= 0:
        raise HTTPException(status_code=400, detail="Repayment amount must be positive")

    # Cap payment to remaining balance so user doesn't overpay
    pay_amount = min(pay_amount, loan.remaining_balance)

    account = await Accounts.find_one(Accounts.acc_no == loan.acc_no)
    if not account:
        raise HTTPException(status_code=404, detail=f"Linked account #{loan.acc_no} not found")

    if account.balance < pay_amount:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient account balance (available: ₹{account.balance:,.2f}, required: ₹{pay_amount:,.2f})",
        )

    balance_before = account.balance
    account.balance = round(account.balance - pay_amount, 2)
    await account.save()

    loan.amount_paid = round(loan.amount_paid + pay_amount, 2)
    loan.remaining_balance = round(max(0.0, loan.remaining_balance - pay_amount), 2)
    if loan.remaining_balance == 0:
        loan.status = "closed"
    await loan.save()

    await record_transaction(
        acc_no=account.acc_no,
        user_id=account.user_id,
        transaction_type="loan_repayment",
        amount=pay_amount,
        balance_before=balance_before,
        balance_after=account.balance,
        description=f"Loan #{loan.loan_id} repayment",
    )

    user = await Users.find_one(Users.user_id == loan.user_id)
    if user:
        background_tasks.add_task(
            send_email,
            user.email,
            f"Loan #{loan.loan_id} Repayment Confirmed",
            render_loan_email(
                event_type="repayment",
                holder_name=account.acc_holder_name,
                loan_id=loan.loan_id,
                loan_type=loan.loan_type,
                amount=pay_amount,
                remaining_balance=loan.remaining_balance,
                emi_amount=loan.emi_amount,
                annual_rate=loan.annual_interest_rate,
            ),
        )

    return {
        "success": True,
        "message": "Loan repayment processed successfully",
        "data": {
            "loan_id": loan.loan_id,
            "amount_paid": pay_amount,
            "remaining_balance": loan.remaining_balance,
            "loan_status": loan.status,
            "account_balance": account.balance,
        },
    }
