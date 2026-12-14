from fastapi import HTTPException, status
from models import Accounts, Users
from schemas import CreateAccount, UpdateAccountbyUser as UpdateAccount, UpdateAccountbyAdmin
from pymongo.errors import DuplicateKeyError
from fastapi import BackgroundTasks
from service.emailService import send_email
from service.emailTemplates import render_transaction_email, render_interest_email
from repository.transactions import record_transaction

DEFAULT_SAVINGS_INTEREST_RATE = 4.0  # 4.0% p.a.

async def get_all():
    """Get all accounts"""
    accounts = await Accounts.find_all().to_list()
    return [account.dict() for account in accounts]


async def create(request: CreateAccount, current_user):
    """Create a new account"""
    if request.balance < 100.0:
        raise HTTPException(
            status_code=400,
            detail="Initial balance must be at least 100"
        )
    
    # Verify user exists
    user = await Users.find_one(Users.user_id == current_user["user_id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Get next auto-increment ID
    next_id = await Accounts.get_next_id()
    
    new_account = Accounts(
        acc_no=next_id,
        acc_holder_name=request.acc_holder_name,
        acc_holder_address=request.acc_holder_address,
        dob=request.dob,
        gender=request.gender,
        acc_type=request.acc_type,
        balance=request.balance,
        ifsc_code=request.ifsc_code,
        branch=request.branch,
        user_id=user.user_id
    )
    
    try:
        await new_account.insert()
        return new_account.dict()
    except DuplicateKeyError:
        raise HTTPException(status_code=400, detail="Account creation failed")


async def destroy(id: int):
    """Delete an account"""
    account = await Accounts.find_one(Accounts.acc_no == id)
    if not account:
        raise HTTPException(status_code=404, detail=f"Account with id {id} not found")
    
    await account.delete()
    return {"message": "Account deleted successfully"}


async def update(id: int, request: UpdateAccount):
    """Update account (user level)"""
    account = await Accounts.find_one(Accounts.acc_no == id)
    if not account:
        raise HTTPException(status_code=404, detail=f"Account with id {id} not found")

    update_data = request.dict(exclude_unset=True)
    if update_data:
        for field, value in update_data.items():
            if field != "acc_no":  # Don't update the ID
                setattr(account, field, value)
        await account.save()

    return account.dict()


async def admin_update(id: int, request: UpdateAccountbyAdmin):
    """Update account (admin level)"""
    account = await Accounts.find_one(Accounts.acc_no == id)
    if not account:
        raise HTTPException(status_code=404, detail=f"Account with id {id} not found")

    update_data = request.dict(exclude_unset=True)
    if update_data:
        for field, value in update_data.items():
            if field != "acc_no":  # Don't update the ID
                setattr(account, field, value)
        await account.save()
        
    return account.dict()


async def show(id: int):
    """Get single account"""
    account = await Accounts.find_one(Accounts.acc_no == id)
    if not account:
        raise HTTPException(status_code=404, detail=f"Account with id {id} not found")
    
    return account.dict()


async def deposit(id: int, amount: float, background_tasks: BackgroundTasks):
    """Deposit money to account and send email notification"""

    # Find account
    account = await Accounts.find_one(Accounts.acc_no == id)

    if not account:
        raise HTTPException(
            status_code=404,
            detail=f"Account with id {id} not found"
        )

    # Validate amount
    if amount <= 0:
        raise HTTPException(
            status_code=400,
            detail="Deposit amount must be positive"
        )

    # Get linked user (email is stored here)
    user = await Users.find_one(Users.user_id == account.user_id)

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Linked user not found"
        )

    # Store previous balance
    previous_balance = account.balance

    # Update balance
    account.balance += amount
    new_balance = account.balance

    # Save account
    await account.save()

    # Record transaction in ledger
    await record_transaction(
        acc_no=account.acc_no,
        user_id=account.user_id,
        transaction_type="deposit",
        amount=amount,
        balance_before=previous_balance,
        balance_after=new_balance,
        description=f"Deposit to Account #{account.acc_no}",
    )

    # ---------------- EMAIL TEMPLATE ----------------
    email_body = render_transaction_email(
        transaction_type="Deposit",
        holder_name=account.acc_holder_name,
        account_no=account.acc_no,
        account_type=account.acc_type,
        amount=amount,
        new_balance=new_balance,
    )
    print("Recipient Email:", user.email)
    # Send email using USER email
    background_tasks.add_task(
        send_email,
        user.email,
        "Deposit Successful",
        email_body
    )

    return {
        "success": True,
        "message": "Deposit completed successfully and email notification sent",
        "data": {
            "account_no": account.acc_no,
            "account_holder": account.acc_holder_name,
            "deposited_amount": amount,
            "previous_balance": previous_balance,
            "available_balance": new_balance,
            "email_sent_to": user.email
        }
    }

async def withdraw(id: int, amount: float, background_tasks: BackgroundTasks):
    """Withdraw money from account and send email notification"""

    # Find account
    account = await Accounts.find_one(Accounts.acc_no == id)

    if not account:
        raise HTTPException(
            status_code=404,
            detail=f"Account with id {id} not found"
        )

    # Validate amount
    if amount <= 0:
        raise HTTPException(
            status_code=400,
            detail="Withdrawal amount must be positive"
        )

    # Check balance
    if amount > account.balance:
        raise HTTPException(
            status_code=400,
            detail="Insufficient funds for withdrawal"
        )

    # Get linked user
    user = await Users.find_one(Users.user_id == account.user_id)

    if not user:
        raise HTTPException(
            status_code=404,
            detail="Linked user not found"
        )

    # Store previous balance
    previous_balance = account.balance

    # Update balance
    account.balance -= amount
    new_balance = account.balance

    # Save account
    await account.save()

    # Record transaction in ledger
    await record_transaction(
        acc_no=account.acc_no,
        user_id=account.user_id,
        transaction_type="withdrawal",
        amount=amount,
        balance_before=previous_balance,
        balance_after=new_balance,
        description=f"Withdrawal from Account #{account.acc_no}",
    )

    # ---------------- EMAIL TEMPLATE ----------------
    email_body = render_transaction_email(
        transaction_type="Withdrawal",
        holder_name=account.acc_holder_name,
        account_no=account.acc_no,
        account_type=account.acc_type,
        amount=amount,
        new_balance=new_balance,
    )

    # Send email
    background_tasks.add_task(
        send_email,
        user.email,
        "Withdrawal Alert",
        email_body
    )

    return {
        "success": True,
        "message": "Withdrawal completed successfully and email notification sent",
        "data": {
            "account_no": account.acc_no,
            "account_holder": account.acc_holder_name,
            "withdrawn_amount": amount,
            "previous_balance": previous_balance,
            "available_balance": new_balance,
            "email_sent_to": user.email
        }
    }


def _is_savings_account(acc_type: str) -> bool:
    return acc_type.strip().lower() in {"saving", "savings"}


def _compute_savings_interest(balance: float, annual_rate: float, months: int) -> float:
    """Computes simple monthly-compounded or pro-rata savings interest."""
    if balance <= 0:
        return 0.0
    return round(balance * (annual_rate / 100.0) * (months / 12.0), 2)


async def preview_savings_interest(
    id: int,
    months: int = 1,
    annual_rate: float | None = None,
    current_user: dict | None = None,
):
    """Preview interest earned for a savings account without modifying balance."""
    account = await Accounts.find_one(Accounts.acc_no == id)
    if not account:
        raise HTTPException(status_code=404, detail=f"Account with id {id} not found")

    if current_user and current_user["role"] != "admin" and account.user_id != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied for this account")

    if not _is_savings_account(account.acc_type):
        raise HTTPException(
            status_code=400,
            detail=f"Interest is only applicable to Savings accounts (current type: '{account.acc_type}')",
        )

    rate = annual_rate if annual_rate is not None else DEFAULT_SAVINGS_INTEREST_RATE
    interest_amount = _compute_savings_interest(account.balance, rate, months)

    return {
        "account_no": account.acc_no,
        "account_type": account.acc_type,
        "current_balance": account.balance,
        "annual_interest_rate": rate,
        "months": months,
        "estimated_interest": interest_amount,
        "projected_balance": round(account.balance + interest_amount, 2),
    }


async def apply_savings_interest(
    id: int,
    months: int,
    annual_rate: float | None,
    background_tasks: BackgroundTasks,
    current_user: dict,
):
    """Credit calculated interest to a single savings account."""
    account = await Accounts.find_one(Accounts.acc_no == id)
    if not account:
        raise HTTPException(status_code=404, detail=f"Account with id {id} not found")

    if current_user["role"] != "admin" and account.user_id != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied for this account")

    if not _is_savings_account(account.acc_type):
        raise HTTPException(
            status_code=400,
            detail=f"Interest is only applicable to Savings accounts (current type: '{account.acc_type}')",
        )

    rate = annual_rate if annual_rate is not None else DEFAULT_SAVINGS_INTEREST_RATE
    interest_amount = _compute_savings_interest(account.balance, rate, months)
    if interest_amount <= 0:
        raise HTTPException(status_code=400, detail="Account balance is too low to accrue interest")

    previous_balance = account.balance
    account.balance = round(account.balance + interest_amount, 2)
    await account.save()

    await record_transaction(
        acc_no=account.acc_no,
        user_id=account.user_id,
        transaction_type="interest_credit",
        amount=interest_amount,
        balance_before=previous_balance,
        balance_after=account.balance,
        description=f"Savings interest credited ({rate:.2f}% p.a. for {months} month(s))",
    )

    user = await Users.find_one(Users.user_id == account.user_id)
    if user:
        background_tasks.add_task(
            send_email,
            user.email,
            "Savings Interest Credited",
            render_interest_email(
                holder_name=account.acc_holder_name,
                account_no=account.acc_no,
                annual_rate=rate,
                months=months,
                interest_amount=interest_amount,
                new_balance=account.balance,
            ),
        )

    return {
        "success": True,
        "message": f"Interest of ₹{interest_amount:,.2f} credited to account #{account.acc_no}",
        "data": {
            "account_no": account.acc_no,
            "annual_interest_rate": rate,
            "months": months,
            "interest_credited": interest_amount,
            "previous_balance": previous_balance,
            "available_balance": account.balance,
        },
    }


async def apply_savings_interest_all(
    months: int,
    annual_rate: float | None,
    background_tasks: BackgroundTasks,
):
    """Admin: credit interest to all savings accounts in the bank."""
    rate = annual_rate if annual_rate is not None else DEFAULT_SAVINGS_INTEREST_RATE
    all_accounts = await Accounts.find_all().to_list()
    credited = []

    for account in all_accounts:
        if not _is_savings_account(account.acc_type):
            continue
        interest_amount = _compute_savings_interest(account.balance, rate, months)
        if interest_amount <= 0:
            continue

        previous_balance = account.balance
        account.balance = round(account.balance + interest_amount, 2)
        await account.save()

        await record_transaction(
            acc_no=account.acc_no,
            user_id=account.user_id,
            transaction_type="interest_credit",
            amount=interest_amount,
            balance_before=previous_balance,
            balance_after=account.balance,
            description=f"Savings interest credited ({rate:.2f}% p.a. for {months} month(s))",
        )

        user = await Users.find_one(Users.user_id == account.user_id)
        if user:
            background_tasks.add_task(
                send_email,
                user.email,
                "Savings Interest Credited",
                render_interest_email(
                    holder_name=account.acc_holder_name,
                    account_no=account.acc_no,
                    annual_rate=rate,
                    months=months,
                    interest_amount=interest_amount,
                    new_balance=account.balance,
                ),
            )

        credited.append({
            "account_no": account.acc_no,
            "interest_credited": interest_amount,
            "new_balance": account.balance,
        })

    return {
        "success": True,
        "message": f"Interest credited to {len(credited)} savings account(s)",
        "annual_interest_rate": rate,
        "months": months,
        "accounts_credited": credited,
    }
