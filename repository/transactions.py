from datetime import datetime
from typing import Optional

from fastapi import BackgroundTasks, HTTPException

from models import Accounts, Transactions, Users
from service.emailService import send_email
from service.emailTemplates import render_transaction_email


async def record_transaction(
    *,
    acc_no: int,
    user_id: int,
    transaction_type: str,
    amount: float,
    balance_before: float,
    balance_after: float,
    description: str,
    reference_acc_no: Optional[int] = None,
) -> Transactions:
    """Persists a new ledger entry in the transactions collection."""
    tx_id = await Transactions.get_next_id()
    tx = Transactions(
        transaction_id=tx_id,
        acc_no=acc_no,
        user_id=user_id,
        transaction_type=transaction_type,
        amount=round(amount, 2),
        balance_before=round(balance_before, 2),
        balance_after=round(balance_after, 2),
        description=description,
        reference_acc_no=reference_acc_no,
    )
    await tx.insert()
    return tx


async def get_all_transactions(
    *,
    transaction_type: Optional[str] = None,
    limit: int = 50,
    skip: int = 0,
):
    """Admin: fetch all transactions with optional type filter."""
    query = Transactions.find_all()
    if transaction_type:
        query = Transactions.find(Transactions.transaction_type == transaction_type)

    txs = await query.sort([("created_at", -1)]).skip(skip).limit(limit).to_list()
    return [tx.dict() for tx in txs]


async def get_user_transactions(
    *,
    user_id: int,
    acc_no: Optional[int] = None,
    transaction_type: Optional[str] = None,
    limit: int = 50,
    skip: int = 0,
):
    """Fetch transactions belonging to the current user."""
    filters = [Transactions.user_id == user_id]
    if acc_no is not None:
        filters.append(Transactions.acc_no == acc_no)
    if transaction_type:
        filters.append(Transactions.transaction_type == transaction_type)

    txs = (
        await Transactions.find(*filters)
        .sort([("created_at", -1)])
        .skip(skip)
        .limit(limit)
        .to_list()
    )
    return [tx.dict() for tx in txs]


async def get_account_transactions(
    *,
    acc_no: int,
    current_user: dict,
    transaction_type: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = 50,
    skip: int = 0,
):
    """Fetch transaction history for a specific account (owner or admin)."""
    account = await Accounts.find_one(Accounts.acc_no == acc_no)
    if not account:
        raise HTTPException(status_code=404, detail=f"Account with id {acc_no} not found")

    if current_user["role"] != "admin" and account.user_id != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied for this account")

    filters = [Transactions.acc_no == acc_no]
    if transaction_type:
        filters.append(Transactions.transaction_type == transaction_type)
    if start_date:
        filters.append(Transactions.created_at >= start_date)
    if end_date:
        filters.append(Transactions.created_at <= end_date)

    txs = (
        await Transactions.find(*filters)
        .sort([("created_at", -1)])
        .skip(skip)
        .limit(limit)
        .to_list()
    )
    return [tx.dict() for tx in txs]


async def transfer_funds(
    *,
    from_acc_no: int,
    to_acc_no: int,
    amount: float,
    description: str,
    current_user: dict,
    background_tasks: BackgroundTasks,
):
    """Transfer funds between two accounts and record both ledger entries."""
    if from_acc_no == to_acc_no:
        raise HTTPException(status_code=400, detail="Source and destination accounts cannot be the same")

    if amount <= 0:
        raise HTTPException(status_code=400, detail="Transfer amount must be greater than zero")

    source = await Accounts.find_one(Accounts.acc_no == from_acc_no)
    if not source:
        raise HTTPException(status_code=404, detail=f"Source account {from_acc_no} not found")

    if current_user["role"] != "admin" and source.user_id != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="You do not own the source account")

    if source.balance < amount:
        raise HTTPException(status_code=400, detail="Insufficient funds for transfer")

    destination = await Accounts.find_one(Accounts.acc_no == to_acc_no)
    if not destination:
        raise HTTPException(status_code=404, detail=f"Destination account {to_acc_no} not found")

    # Update balances
    src_before = source.balance
    source.balance = round(source.balance - amount, 2)
    await source.save()

    dst_before = destination.balance
    destination.balance = round(destination.balance + amount, 2)
    await destination.save()

    # Record both transactions
    await record_transaction(
        acc_no=source.acc_no,
        user_id=source.user_id,
        transaction_type="transfer_out",
        amount=amount,
        balance_before=src_before,
        balance_after=source.balance,
        description=f"{description} (To Acc #{destination.acc_no})",
        reference_acc_no=destination.acc_no,
    )
    await record_transaction(
        acc_no=destination.acc_no,
        user_id=destination.user_id,
        transaction_type="transfer_in",
        amount=amount,
        balance_before=dst_before,
        balance_after=destination.balance,
        description=f"{description} (From Acc #{source.acc_no})",
        reference_acc_no=source.acc_no,
    )

    # Send email alerts
    src_user = await Users.find_one(Users.user_id == source.user_id)
    dst_user = await Users.find_one(Users.user_id == destination.user_id)

    if src_user:
        background_tasks.add_task(
            send_email,
            src_user.email,
            "Debit Transfer Alert",
            render_transaction_email(
                transaction_type="Withdrawal",
                holder_name=source.acc_holder_name,
                account_no=source.acc_no,
                account_type=source.acc_type,
                amount=amount,
                new_balance=source.balance,
            ),
        )

    if dst_user:
        background_tasks.add_task(
            send_email,
            dst_user.email,
            "Credit Transfer Alert",
            render_transaction_email(
                transaction_type="Deposit",
                holder_name=destination.acc_holder_name,
                account_no=destination.acc_no,
                account_type=destination.acc_type,
                amount=amount,
                new_balance=destination.balance,
            ),
        )

    return {
        "success": True,
        "message": "Transfer completed successfully",
        "data": {
            "from_acc_no": source.acc_no,
            "to_acc_no": destination.acc_no,
            "amount": amount,
            "source_available_balance": source.balance,
        },
    }
