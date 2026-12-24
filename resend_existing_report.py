import os
import smtplib
import ssl
from pathlib import Path
from email.message import EmailMessage
from fk_common import env
from Auto_Email_Flipkart_OnlyJk import _duration_label
from product_resolver import short_product_name

BASE = Path(__file__).resolve().parent
REQUEST_ID = "REQ-20261023-2"
REPORT_DIR = BASE / "reports" / REQUEST_ID

# Find the existing Excel report.
workbooks = list(REPORT_DIR.glob("*.xlsx"))
if len(workbooks) != 1:
    raise RuntimeError(
        f"Expected exactly one Excel report; found {len(workbooks)}"
    )

# Read the original request to get the intended recipient.
import json

status = json.loads(
    (REPORT_DIR / "request_status.json").read_text(encoding="utf-8")
)

# The request status deliberately omits recipient_email.
# Set this environment variable to the recipient from the Google Form.
recipient = os.environ.get("RECIPIENT_EMAIL", "").strip()
if not recipient:
    raise RuntimeError(
        "Set RECIPIENT_EMAIL to the recipient from the Google Form."
    )

user = env("SMTP_USER")
password = env("SMTP_APP_PASSWORD")
if not user or not password:
    raise RuntimeError("SMTP configuration is incomplete.")

result = status.get("result", {})
product = short_product_name(status.get("product_name_resolved") or status.get("product_name"))
start = status.get("start_date")
end = status.get("end_date")
platform = "Flipkart"
span = _duration_label(status.get("duration"), status.get("duration_unit"), start, end)
# Same rule as the original email: any run that produced a report is "Completed", otherwise "Failed".
status_label = "Completed" if str(result.get("status", "")).strip().lower() in ("success", "partial") else "Failed"

msg = EmailMessage()
msg["From"] = user
msg["To"] = recipient
if os.environ.get("EXTRA_RECIPIENTS", "").strip():
    msg["Cc"] = os.environ["EXTRA_RECIPIENTS"].strip()
msg["Subject"] = f"{platform} review report: {product} ({start} to {end})"
msg["X-Request-ID"] = REQUEST_ID
msg.set_content(
    f"Report: {platform} review report\n"
    f"Platform: {platform}\n"
    f"Product name: {product}\n"
    f"Review date range: {start} to {end} ({span})\n"
    f"Status: {status_label}\n\n"
    "The attached workbook contains the individually extracted reviews."
)

workbook = workbooks[0]
msg.add_attachment(
    workbook.read_bytes(),
    maintype="application",
    subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    filename=workbook.name,
)

with smtplib.SMTP(
    env("SMTP_SERVER", "smtp.gmail.com"),
    int(env("SMTP_PORT", "587")),
    timeout=60,
) as smtp:
    smtp.ehlo()
    smtp.starttls(context=ssl.create_default_context())
    smtp.ehlo()
    smtp.login(user, password)
    smtp.send_message(msg)

print("Existing report email submitted successfully.")
print("Request ID:", REQUEST_ID)
print("Workbook:", workbook.name)
