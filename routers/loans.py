from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from auth import admin_only, get_current_user, user_or_admin
from repository import loans as loans_repo
from schemas import LoanApplyRequest, LoanRepayRequest, ShowLoan

router = APIRouter(prefix="/loans", tags=["Loans"])


@router.get("/calculate", status_code=status.HTTP_200_OK)
async def calculate_loan_emi(
    principal: float = Query(..., gt=0),
    annual_interest_rate: float = Query(..., gt=0, le=50),
    tenure_months: int = Query(..., ge=1, le=360),
):
    """Calculate monthly EMI, total interest, and total payable amount."""
    return loans_repo.calculate_emi_schedule(principal, annual_interest_rate, tenure_months)


@router.post("/apply", status_code=status.HTTP_201_CREATED, response_model=ShowLoan)
async def apply_loan(
    request: LoanApplyRequest,
    current_user=Depends(user_or_admin),
):
    """Apply for a new loan linked to a bank account."""
    return await loans_repo.apply_for_loan(
        acc_no=request.acc_no,
        loan_type=request.loan_type,
        principal_amount=request.principal_amount,
        tenure_months=request.tenure_months,
        annual_interest_rate=request.annual_interest_rate,
        current_user=current_user,
    )


@router.get("/my", status_code=status.HTTP_200_OK, response_model=List[ShowLoan])
async def get_my_loans(current_user=Depends(get_current_user)):
    """List all loans belonging to the current user."""
    return await loans_repo.get_user_loans(current_user["user_id"])


@router.get("/", status_code=status.HTTP_200_OK, response_model=List[ShowLoan])
async def get_all_loans(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user=Depends(admin_only),
):
    """Admin: list all loans across the bank."""
    return await loans_repo.get_all_loans(status_filter=status_filter)


@router.get("/{loan_id}", status_code=status.HTTP_200_OK, response_model=ShowLoan)
async def get_loan(loan_id: int, current_user=Depends(user_or_admin)):
    """Get details of a specific loan."""
    return await loans_repo.get_loan_by_id(loan_id, current_user)


@router.post("/{loan_id}/approve", status_code=status.HTTP_200_OK)
async def approve_loan(
    loan_id: int,
    background_tasks: BackgroundTasks,
    current_user=Depends(admin_only),
):
    """Admin: approve a pending loan and disburse funds into the linked account."""
    return await loans_repo.approve_loan(loan_id, background_tasks)


@router.post("/{loan_id}/reject", status_code=status.HTTP_200_OK)
async def reject_loan(loan_id: int, current_user=Depends(admin_only)):
    """Admin: reject a pending loan application."""
    return await loans_repo.reject_loan(loan_id)


@router.post("/{loan_id}/repay", status_code=status.HTTP_200_OK)
async def repay_loan(
    loan_id: int,
    background_tasks: BackgroundTasks,
    request: LoanRepayRequest = LoanRepayRequest(),
    current_user=Depends(user_or_admin),
):
    """Repay an approved loan (defaults to 1 monthly EMI if amount is omitted)."""
    return await loans_repo.repay_loan(
        loan_id=loan_id,
        amount=request.amount,
        current_user=current_user,
        background_tasks=background_tasks,
    )
