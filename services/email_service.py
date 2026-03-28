import aiosmtplib
from email.message import EmailMessage
from core.config import settings
from datetime import datetime

async def send_email(subject: str, body: str, to: str, attachment_path: str = None, html_body: str = None):
    message = EmailMessage()
    message["From"] = settings.SMTP_USERNAME
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    
    if html_body:
        message.add_alternative(html_body, subtype='html')

    if attachment_path:
        with open(attachment_path, "rb") as f:
            pdf_data = f.read()
            message.add_attachment(pdf_data, maintype="application", subtype="pdf", filename="Report.pdf")

    try:
        await aiosmtplib.send(
            message,
            hostname=settings.SMTP_SERVER,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USERNAME,
            password=settings.SMTP_PASSWORD,
            use_tls=False,
            start_tls=True,
        )
    except Exception as e:
        print(f"Error sending email: {e}")

async def send_new_user_alert(user_email: str):
    subject = "New System Signup - Aura"
    body = f"A new user has registered on Aura.\n\nEmail: {user_email}\nTimestamp: {datetime.utcnow()}"
    await send_email(subject, body, settings.CFO_EMAIL)
    await send_email(subject, body, settings.CEO_EMAIL)
