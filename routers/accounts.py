from fastapi import APIRouter, Depends, status, HTTPException, BackgroundTasks, Query
from typing import List, Optional

from repository import accounts as accounts_repo
from schemas import ShowAccount, UpdateAccountbyUser, UpdateAccountbyAdmin, CreateAccount, InterestApplyRequest
from auth import admin_only, get_current_user, user_or_admin, user_only 

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get("/", status_code=200, response_model=List[ShowAccount])
async def all(current_user=Depends(admin_only)):
    return await accounts_repo.get_all()


@router.post("/", status_code=status.HTTP_201_CREATED, response_model=ShowAccount)
async def create(request: CreateAccount, current_user=Depends(user_or_admin)):
    return await accounts_repo.create(request, current_user)    


@router.delete("/{id}", status_code=status.HTTP_200_OK)
async def destroy(id: int, current_user=Depends(admin_only)):
    return await accounts_repo.destroy(id)


@router.patch("/{id}", status_code=status.HTTP_202_ACCEPTED, response_model=ShowAccount)
async def update(id: int, request: UpdateAccountbyUser, current_user=Depends(user_only)):
    return await accounts_repo.update(id, request)


@router.put("/{id}/admin", status_code=status.HTTP_202_ACCEPTED, response_model=ShowAccount)
async def admin_update(id: int, request: UpdateAccountbyAdmin, current_user=Depends(admin_only)):
    return await accounts_repo.admin_update(id, request)  


@router.get("/{id}", status_code=200, response_model=ShowAccount)
async def show(id: int, current_user=Depends(user_or_admin)):
    return await accounts_repo.show(id)


@router.post("/{id}/deposit", status_code=status.HTTP_200_OK)
async def deposit(
    id: int,
    amount: float,
    background_tasks: BackgroundTasks,
    current_user=Depends(user_or_admin)
):
    if amount <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Deposit amount must be greater than zero."
        )

    return await accounts_repo.deposit(id, amount, background_tasks)


# ---------------- WITHDRAW ----------------
@router.post("/{id}/withdraw", status_code=status.HTTP_200_OK)
async def withdraw(
    id: int,
    amount: float,
    background_tasks: BackgroundTasks,
    current_user=Depends(user_or_admin)
):
    if amount <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Withdrawal amount must be greater than zero."
        )

    return await accounts_repo.withdraw(id, amount, background_tasks)


# ---------------- SAVINGS INTEREST ----------------
@router.get("/{id}/interest/preview", status_code=status.HTTP_200_OK)
async def preview_interest(
    id: int,
    months: int = Query(default=1, ge=1, le=120),
    annual_rate: Optional[float] = Query(default=None, gt=0, le=50),
    current_user=Depends(user_or_admin),
):
    """Preview accrued interest for a savings account."""
    return await accounts_repo.preview_savings_interest(
        id=id,
        months=months,
        annual_rate=annual_rate,
        current_user=current_user,
    )


@router.post("/{id}/interest/apply", status_code=status.HTTP_200_OK)
async def apply_interest(
    id: int,
    background_tasks: BackgroundTasks,
    request: InterestApplyRequest = InterestApplyRequest(),
    current_user=Depends(user_or_admin),
):
    """Credit interest to a savings account."""
    return await accounts_repo.apply_savings_interest(
        id=id,
        months=request.months,
        annual_rate=request.annual_rate,
        background_tasks=background_tasks,
        current_user=current_user,
    )


@router.post("/interest/apply-all", status_code=status.HTTP_200_OK)
async def apply_interest_all_savings(
    background_tasks: BackgroundTasks,
    request: InterestApplyRequest = InterestApplyRequest(),
    current_user=Depends(admin_only),
):
    """Admin: credit interest to all savings accounts."""
    return await accounts_repo.apply_savings_interest_all(
        months=request.months,
        annual_rate=request.annual_rate,
        background_tasks=background_tasks,
    )