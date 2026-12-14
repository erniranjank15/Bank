from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from auth import admin_only, get_current_user, user_or_admin
from repository import transactions as tx_repo
from schemas import ShowTransaction, TransferRequest

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("/my", status_code=status.HTTP_200_OK, response_model=List[ShowTransaction])
async def get_my_transactions(
    acc_no: Optional[int] = Query(default=None),
    transaction_type: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    skip: int = Query(default=0, ge=0),
    current_user=Depends(get_current_user),
):
    """Get transaction history for the currently logged-in user."""
    return await tx_repo.get_user_transactions(
        user_id=current_user["user_id"],
        acc_no=acc_no,
        transaction_type=transaction_type,
        limit=limit,
        skip=skip,
    )


@router.get("/account/{acc_no}", status_code=status.HTTP_200_OK, response_model=List[ShowTransaction])
async def get_account_transactions(
    acc_no: int,
    transaction_type: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    skip: int = Query(default=0, ge=0),
    current_user=Depends(user_or_admin),
):
    """Get transaction history for a specific account (owner or admin)."""
    return await tx_repo.get_account_transactions(
        acc_no=acc_no,
        current_user=current_user,
        transaction_type=transaction_type,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        skip=skip,
    )


@router.get("/", status_code=status.HTTP_200_OK, response_model=List[ShowTransaction])
async def get_all_transactions(
    transaction_type: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    skip: int = Query(default=0, ge=0),
    current_user=Depends(admin_only),
):
    """Admin: get all transactions across all accounts."""
    return await tx_repo.get_all_transactions(
        transaction_type=transaction_type,
        limit=limit,
        skip=skip,
    )


@router.post("/transfer/{from_acc_no}", status_code=status.HTTP_200_OK)
async def transfer_between_accounts(
    from_acc_no: int,
    request: TransferRequest,
    background_tasks: BackgroundTasks,
    current_user=Depends(user_or_admin),
):
    """Transfer funds from one account to another."""
    return await tx_repo.transfer_funds(
        from_acc_no=from_acc_no,
        to_acc_no=request.to_acc_no,
        amount=request.amount,
        description=request.description or "Fund Transfer",
        current_user=current_user,
        background_tasks=background_tasks,
    )
