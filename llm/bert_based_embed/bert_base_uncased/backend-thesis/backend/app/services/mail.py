import smtplib
from email.message import EmailMessage
import dotenv
import os

dotenv.load_dotenv()

EMAIL_HOST = os.getenv("EMAIL_HOST")
EMAIL_PORT = os.getenv("EMAIL_PORT")
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
def send_email(subject: str, body: str, to_email: str):
    print(f"Sending email to {to_email} with subject: {subject}")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = to_email

    # Nếu muốn có cả plain text lẫn HTML (phòng khi email client không hỗ trợ HTML)
    msg.set_content("This email requires an HTML-compatible client to view properly.")
    msg.add_alternative(body, subtype="html")

    with smtplib.SMTP(EMAIL_HOST, EMAIL_PORT) as smtp:
        smtp.starttls()
        smtp.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        smtp.send_message(msg)

    print("Email sent successfully.")
