from datetime import datetime, timezone, timedelta
from html import escape


def _format_ist_timestamp() -> str:
    """Returns current timestamp formatted in IST for transaction receipts."""
    ist = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(ist).strftime("%d %b %Y, %I:%M %p IST")


def _base_email_layout(
    *,
    subtitle: str,
    badge_text: str,
    badge_bg: str,
    badge_color: str,
    title: str,
    body_html: str,
    footer_note: str = "This is an automated notification from NK Bank. Please do not reply to this email.",
) -> str:
    """Shared responsive, email-client-safe wrapper for all NK Bank emails."""
    year = datetime.now().year
    safe_subtitle = escape(subtitle)
    safe_badge_text = escape(badge_text)
    safe_title = escape(title)
    safe_footer_note = escape(footer_note)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title}</title>
</head>
<body style="margin: 0; padding: 0; background-color: #f1f5f9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #0f172a; -webkit-font-smoothing: antialiased;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #f1f5f9; padding: 32px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="max-width: 560px; background-color: #ffffff; border-radius: 16px; overflow: hidden; border: 1px solid #e2e8f0; box-shadow: 0 4px 24px rgba(15, 23, 42, 0.06);">

          <!-- Brand Header -->
          <tr>
            <td style="background: linear-gradient(135deg, #0f2942 0%, #1e3a5f 100%); background-color: #0f2942; padding: 26px 32px;">
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                <tr>
                  <td>
                    <span style="display: inline-block; background-color: #38bdf8; color: #0f2942; font-weight: 800; font-size: 13px; letter-spacing: 1px; padding: 5px 10px; border-radius: 6px; vertical-align: middle;">NK</span>
                    <span style="color: #ffffff; font-size: 20px; font-weight: 700; letter-spacing: 0.4px; margin-left: 8px; vertical-align: middle;">NK Bank</span>
                  </td>
                  <td align="right" style="color: #93c5fd; font-size: 11px; font-weight: 600; letter-spacing: 1.2px; text-transform: uppercase;">
                    {safe_subtitle}
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Main Content -->
          <tr>
            <td style="padding: 32px;">
              <!-- Status Badge -->
              <div style="margin-bottom: 16px;">
                <span style="display: inline-block; background-color: {badge_bg}; color: {badge_color}; font-size: 12px; font-weight: 700; padding: 5px 12px; border-radius: 999px; letter-spacing: 0.3px;">
                  {safe_badge_text}
                </span>
              </div>

              <!-- Title -->
              <h1 style="margin: 0 0 18px 0; font-size: 22px; font-weight: 700; color: #0f172a; line-height: 1.3;">
                {safe_title}
              </h1>

              {body_html}
            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td style="background-color: #f8fafc; border-top: 1px solid #e2e8f0; padding: 20px 32px; text-align: center;">
              <p style="margin: 0 0 6px 0; font-size: 12px; color: #64748b; line-height: 1.5;">
                {safe_footer_note}
              </p>
              <p style="margin: 0; font-size: 11px; color: #94a3b8;">
                &copy; {year} NK Bank. All rights reserved.
              </p>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def render_transaction_email(
    *,
    transaction_type: str,
    holder_name: str,
    account_no: int,
    account_type: str,
    amount: float,
    new_balance: float,
) -> str:
    """
    Renders a modern transaction receipt email for Deposit or Withdrawal.
    """
    is_deposit = transaction_type.lower() == "deposit"
    safe_name = escape(holder_name)
    safe_acc_type = escape(account_type.capitalize())
    timestamp = _format_ist_timestamp()

    if is_deposit:
        subtitle = "Credit Alert"
        badge_text = "&#10003; Deposit Confirmed"
        badge_bg = "#dcfce7"
        badge_color = "#15803d"
        title = "Money Added to Your Account"
        amount_prefix = "+"
        amount_color = "#16a34a"
        hero_bg = "#f0fdf4"
        hero_border = "#bbf7d0"
        intro_text = "Your account has been credited successfully. Here is a summary of your transaction:"
        security_box = ""
    else:
        subtitle = "Debit Alert"
        badge_text = "&#8593; Withdrawal Processed"
        badge_bg = "#fee2e2"
        badge_color = "#b91c1c"
        title = "Withdrawal Alert"
        amount_prefix = "-"
        amount_color = "#dc2626"
        hero_bg = "#fef2f2"
        hero_border = "#fecaca"
        intro_text = "A debit transaction has been processed from your account. Here are the details:"
        security_box = """
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin-top: 22px; background-color: #fffbeb; border: 1px solid #fde68a; border-radius: 10px;">
          <tr>
            <td style="padding: 14px 16px; font-size: 13px; color: #92400e; line-height: 1.5;">
              <strong>Security Notice:</strong> If you did not authorize this transaction, please contact NK Bank customer support immediately to secure your account.
            </td>
          </tr>
        </table>
        """

    body_html = f"""
      <p style="margin: 0 0 16px 0; font-size: 15px; color: #334155; line-height: 1.6;">
        Dear <strong style="color: #0f172a;">{safe_name}</strong>,
      </p>
      <p style="margin: 0 0 22px 0; font-size: 14px; color: #475569; line-height: 1.6;">
        {intro_text}
      </p>

      <!-- Hero Amount Card -->
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: {hero_bg}; border: 1px solid {hero_border}; border-radius: 12px; margin-bottom: 22px;">
        <tr>
          <td style="padding: 20px; text-align: center;">
            <div style="font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.8px; color: #64748b; margin-bottom: 6px;">
              {"Deposited Amount" if is_deposit else "Withdrawn Amount"}
            </div>
            <div style="font-size: 28px; font-weight: 800; color: {amount_color}; word-break: break-word; line-height: 1.2;">
              {amount_prefix}&#8377;{amount:,.2f}
            </div>
          </td>
        </tr>
      </table>

      <!-- Transaction Details Table -->
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; overflow: hidden;">
        <tr>
          <td style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; color: #64748b;">
            Account Number
          </td>
          <td align="right" style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; font-weight: 600; color: #0f172a;">
            #{account_no} ({safe_acc_type})
          </td>
        </tr>
        <tr>
          <td style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; color: #64748b;">
            Transaction Type
          </td>
          <td align="right" style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; font-weight: 600; color: #0f172a;">
            {escape(transaction_type)}
          </td>
        </tr>
        <tr>
          <td style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; color: #64748b;">
            Date &amp; Time
          </td>
          <td align="right" style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; font-weight: 500; color: #334155;">
            {timestamp}
          </td>
        </tr>
        <tr>
          <td style="padding: 14px 18px; font-size: 14px; font-weight: 600; color: #0f172a; background-color: #f1f5f9;">
            Available Balance
          </td>
          <td align="right" style="padding: 14px 18px; font-size: 15px; font-weight: 700; color: #0f172a; background-color: #f1f5f9; word-break: break-word;">
            &#8377;{new_balance:,.2f}
          </td>
        </tr>
      </table>

      {security_box}

      <p style="margin: 24px 0 0 0; font-size: 14px; color: #475569; line-height: 1.6;">
        Thank you for banking with <strong style="color: #0f172a;">NK Bank</strong>.
      </p>
    """

    return _base_email_layout(
        subtitle=subtitle,
        badge_text=badge_text,
        badge_bg=badge_bg,
        badge_color=badge_color,
        title=title,
        body_html=body_html,
    )


def render_otp_email(*, username: str, otp_code: str, expiry_minutes: int) -> str:
    """Renders a modern password-reset OTP email."""
    safe_username = escape(username)
    safe_otp = escape(otp_code)

    body_html = f"""
      <p style="margin: 0 0 16px 0; font-size: 15px; color: #334155; line-height: 1.6;">
        Hello <strong style="color: #0f172a;">{safe_username}</strong>,
      </p>
      <p style="margin: 0 0 22px 0; font-size: 14px; color: #475569; line-height: 1.6;">
        We received a request to reset your NK Bank password. Enter the verification code below to continue. This code expires in <strong style="color: #0f172a;">{expiry_minutes} minutes</strong>.
      </p>

      <!-- OTP Box -->
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin: 24px 0;">
        <tr>
          <td align="center" style="background-color: #f0f9ff; border: 2px dashed #7dd3fc; border-radius: 12px; padding: 24px 16px;">
            <div style="font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 1.2px; color: #0369a1; margin-bottom: 10px;">
              One-Time Password
            </div>
            <div style="font-family: 'Courier New', Courier, monospace; font-size: 36px; font-weight: 800; letter-spacing: 10px; color: #0f2942; padding-left: 10px;">
              {safe_otp}
            </div>
          </td>
        </tr>
      </table>

      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px;">
        <tr>
          <td style="padding: 14px 16px; font-size: 13px; color: #64748b; line-height: 1.5;">
            <strong style="color: #334155;">Security Tip:</strong> Never share this OTP with anyone, including NK Bank staff. If you did not request a password reset, you can safely ignore this email.
          </td>
        </tr>
      </table>
    """

    return _base_email_layout(
        subtitle="Account Security",
        badge_text="&#128274; Password Reset",
        badge_bg="#e0f2fe",
        badge_color="#0369a1",
        title="Your Verification Code",
        body_html=body_html,
    )


def render_test_email() -> str:
    """Renders a clean system verification test email."""
    timestamp = _format_ist_timestamp()
    body_html = f"""
      <p style="margin: 0 0 16px 0; font-size: 15px; color: #334155; line-height: 1.6;">
        Your NK Bank transactional email service is configured and operating normally.
      </p>
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px;">
        <tr>
          <td style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; color: #64748b;">
            Service Provider
          </td>
          <td align="right" style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; font-weight: 600; color: #0f172a;">
            Brevo Transactional API
          </td>
        </tr>
        <tr>
          <td style="padding: 13px 18px; font-size: 13px; color: #64748b;">
            Checked At
          </td>
          <td align="right" style="padding: 13px 18px; font-size: 13px; font-weight: 500; color: #334155;">
            {timestamp}
          </td>
        </tr>
      </table>
    """

    return _base_email_layout(
        subtitle="System Check",
        badge_text="&#10003; Email Service Active",
        badge_bg="#dcfce7",
        badge_color="#15803d",
        title="Email Delivery Test Successful",
        body_html=body_html,
    )


def render_interest_email(
    *,
    holder_name: str,
    account_no: int,
    annual_rate: float,
    months: int,
    interest_amount: float,
    new_balance: float,
) -> str:
    """Renders a Savings Account interest credit notification email."""
    safe_name = escape(holder_name)
    timestamp = _format_ist_timestamp()

    body_html = f"""
      <p style="margin: 0 0 16px 0; font-size: 15px; color: #334155; line-height: 1.6;">
        Dear <strong style="color: #0f172a;">{safe_name}</strong>,
      </p>
      <p style="margin: 0 0 22px 0; font-size: 14px; color: #475569; line-height: 1.6;">
        Interest for <strong>{months} month(s)</strong> at <strong>{annual_rate:.2f}% p.a.</strong> has been credited to your Savings Account.
      </p>

      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 12px; margin-bottom: 22px;">
        <tr>
          <td style="padding: 20px; text-align: center;">
            <div style="font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.8px; color: #64748b; margin-bottom: 6px;">
              Interest Credited
            </div>
            <div style="font-size: 28px; font-weight: 800; color: #16a34a; word-break: break-word; line-height: 1.2;">
              +&#8377;{interest_amount:,.2f}
            </div>
          </td>
        </tr>
      </table>

      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; overflow: hidden;">
        <tr>
          <td style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; color: #64748b;">Account Number</td>
          <td align="right" style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; font-weight: 600; color: #0f172a;">#{account_no} (Savings)</td>
        </tr>
        <tr>
          <td style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; color: #64748b;">Interest Rate</td>
          <td align="right" style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; font-weight: 600; color: #0f172a;">{annual_rate:.2f}% p.a.</td>
        </tr>
        <tr>
          <td style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; color: #64748b;">Credited On</td>
          <td align="right" style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; font-weight: 500; color: #334155;">{timestamp}</td>
        </tr>
        <tr>
          <td style="padding: 14px 18px; font-size: 14px; font-weight: 600; color: #0f172a; background-color: #f1f5f9;">Available Balance</td>
          <td align="right" style="padding: 14px 18px; font-size: 15px; font-weight: 700; color: #0f172a; background-color: #f1f5f9;">&#8377;{new_balance:,.2f}</td>
        </tr>
      </table>
    """

    return _base_email_layout(
        subtitle="Savings Interest",
        badge_text="&#10003; Interest Credited",
        badge_bg="#dcfce7",
        badge_color="#15803d",
        title="Savings Interest Added",
        body_html=body_html,
    )


def render_loan_email(
    *,
    event_type: str,
    holder_name: str,
    loan_id: int,
    loan_type: str,
    amount: float,
    remaining_balance: float,
    emi_amount: float,
    annual_rate: float,
) -> str:
    """Renders a Loan Disbursement or Loan Repayment confirmation email."""
    safe_name = escape(holder_name)
    safe_loan_type = escape(loan_type.capitalize())
    timestamp = _format_ist_timestamp()
    is_disbursement = event_type == "disbursement"

    if is_disbursement:
        subtitle = "Loan Disbursed"
        badge_text = "&#10003; Loan Approved & Disbursed"
        badge_bg = "#dcfce7"
        badge_color = "#15803d"
        title = "Your Loan Has Been Disbursed"
        hero_label = "Disbursed Principal"
        hero_color = "#16a34a"
        hero_bg = "#f0fdf4"
        hero_border = "#bbf7d0"
        amount_prefix = "+"
        intro = "Congratulations! Your loan application has been approved and the amount has been credited to your linked bank account."
    else:
        subtitle = "Loan Repayment"
        badge_text = "&#10003; Repayment Received"
        badge_bg = "#e0f2fe"
        badge_color = "#0369a1"
        title = "Loan Repayment Confirmation"
        hero_label = "Amount Paid"
        hero_color = "#0369a1"
        hero_bg = "#f0f9ff"
        hero_border = "#bae6fd"
        amount_prefix = ""
        intro = "Thank you! Your loan repayment has been processed successfully."

    body_html = f"""
      <p style="margin: 0 0 16px 0; font-size: 15px; color: #334155; line-height: 1.6;">
        Dear <strong style="color: #0f172a;">{safe_name}</strong>,
      </p>
      <p style="margin: 0 0 22px 0; font-size: 14px; color: #475569; line-height: 1.6;">
        {intro}
      </p>

      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: {hero_bg}; border: 1px solid {hero_border}; border-radius: 12px; margin-bottom: 22px;">
        <tr>
          <td style="padding: 20px; text-align: center;">
            <div style="font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.8px; color: #64748b; margin-bottom: 6px;">
              {hero_label}
            </div>
            <div style="font-size: 28px; font-weight: 800; color: {hero_color}; word-break: break-word; line-height: 1.2;">
              {amount_prefix}&#8377;{amount:,.2f}
            </div>
          </td>
        </tr>
      </table>

      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; overflow: hidden;">
        <tr>
          <td style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; color: #64748b;">Loan ID &amp; Type</td>
          <td align="right" style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; font-weight: 600; color: #0f172a;">#{loan_id} ({safe_loan_type})</td>
        </tr>
        <tr>
          <td style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; color: #64748b;">Interest Rate / EMI</td>
          <td align="right" style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; font-weight: 600; color: #0f172a;">{annual_rate:.2f}% p.a. / &#8377;{emi_amount:,.2f}</td>
        </tr>
        <tr>
          <td style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; color: #64748b;">Processed On</td>
          <td align="right" style="padding: 13px 18px; border-bottom: 1px solid #e2e8f0; font-size: 13px; font-weight: 500; color: #334155;">{timestamp}</td>
        </tr>
        <tr>
          <td style="padding: 14px 18px; font-size: 14px; font-weight: 600; color: #0f172a; background-color: #f1f5f9;">Remaining Loan Balance</td>
          <td align="right" style="padding: 14px 18px; font-size: 15px; font-weight: 700; color: #0f172a; background-color: #f1f5f9;">&#8377;{remaining_balance:,.2f}</td>
        </tr>
      </table>
    """

    return _base_email_layout(
        subtitle=subtitle,
        badge_text=badge_text,
        badge_bg=badge_bg,
        badge_color=badge_color,
        title=title,
        body_html=body_html,
    )
