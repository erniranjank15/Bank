import pytest
from fastapi.testclient import TestClient

from main import app
from repository.accounts import _compute_savings_interest, _is_savings_account
from repository.loans import calculate_emi_schedule
from service.emailTemplates import render_interest_email, render_loan_email


def test_savings_interest_helpers():
    assert _is_savings_account("saving") is True
    assert _is_savings_account("Savings") is True
    assert _is_savings_account("current") is False

    # 10,000 at 4% p.a. for 12 months = 400.00
    assert _compute_savings_interest(10000.0, 4.0, 12) == 400.0
    # 12,000 at 4% p.a. for 1 month = 40.00
    assert _compute_savings_interest(12000.0, 4.0, 1) == 40.0
    assert _compute_savings_interest(0.0, 4.0, 12) == 0.0


def test_loan_emi_calculation():
    schedule = calculate_emi_schedule(principal=100000.0, annual_interest_rate=12.0, tenure_months=12)
    assert schedule["principal_amount"] == 100000.0
    assert schedule["emi_amount"] == 8884.88
    assert schedule["total_payable"] == round(8884.88 * 12, 2)
    assert schedule["total_interest"] > 0


def test_loan_calculate_endpoint():
    client = TestClient(app)
    res = client.get("/loans/calculate?principal=100000&annual_interest_rate=12&tenure_months=12")
    assert res.status_code == 200
    body = res.json()
    assert body["emi_amount"] == 8884.88
    assert body["tenure_months"] == 12


def test_new_routes_registered():
    paths = set(app.openapi()["paths"].keys())
    expected = {
        "/transactions/my",
        "/transactions/account/{acc_no}",
        "/transactions/",
        "/transactions/transfer/{from_acc_no}",
        "/accounts/{id}/interest/preview",
        "/accounts/{id}/interest/apply",
        "/accounts/interest/apply-all",
        "/loans/calculate",
        "/loans/apply",
        "/loans/my",
        "/loans/",
        "/loans/{loan_id}",
        "/loans/{loan_id}/approve",
        "/loans/{loan_id}/reject",
        "/loans/{loan_id}/repay",
    }
    missing = expected - paths
    assert not missing, f"Missing routes: {missing}"


def test_new_email_templates():
    interest_html = render_interest_email(
        holder_name="Datta Kasote",
        account_no=15,
        annual_rate=4.0,
        months=3,
        interest_amount=250.0,
        new_balance=25250.0,
    )
    assert "Interest Credited" in interest_html
    assert "+&#8377;250.00" in interest_html

    loan_html = render_loan_email(
        event_type="disbursement",
        holder_name="Datta Kasote",
        loan_id=1,
        loan_type="personal",
        amount=50000.0,
        remaining_balance=53309.40,
        emi_amount=4442.44,
        annual_rate=12.0,
    )
    assert "Your Loan Has Been Disbursed" in loan_html
    assert "+&#8377;50,000.00" in loan_html
