
import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
    raise ValueError("Gmail credentials missing in .env file")

msg = EmailMessage()
msg["Subject"] = "Utsav Copilot - Gmail Test"
msg["From"] = GMAIL_ADDRESS
msg["To"] = GMAIL_ADDRESS

msg.set_content("""
Hello!

Utsav Copilot Gmail integration is working successfully.

Your AI Event Planner can now send email notifications.

Regards,
Utsav Copilot Bot
""")

try:
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        server.send_message(msg)

    print("SUCCESS: Test email sent!")

except Exception as e:
    print("GMAIL ERROR:", e)
