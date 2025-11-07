import smtplib
from email.message import EmailMessage

def send_email(subject: str, body: str, to_email: str):
    print(f"Sending email to {to_email} with subject: {subject}")

    EMAIL_HOST = "smtp.gmail.com"
    EMAIL_PORT = 587
    EMAIL_ADDRESS = "claude.ai.c6@gmail.com"
    EMAIL_PASSWORD = "dqug pcwc clhg srtu"  # App Password, không phải mật khẩu Gmail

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
