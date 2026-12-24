from email.message import EmailMessage

import aiosmtplib

from app.config import get_settings

IMPLICIT_TLS_PORT = 465
STARTTLS_PORT = 587


async def send_verification(recipient: str, token: str) -> None:
    await send_email(recipient, "Verify your email", f"/verify?token={token}")


async def send_password_reset(recipient: str, token: str) -> None:
    await send_email(recipient, "Reset your password", f"/reset-password?token={token}")


async def send_email(recipient: str, subject: str, path: str) -> None:
    settings = get_settings()
    link = settings.app_origin + path
    if not settings.smtp_host:
        # Printed by hand: a full MIME message would wrap and encode the link.
        print(f"To: {recipient}\nSubject: {subject}\n\n{link}\n", flush=True)
        return
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(link)
    try:
        await aiosmtplib.send(
            message,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_user,
            password=settings.smtp_password,
            use_tls=settings.smtp_port == IMPLICIT_TLS_PORT,
            # On 587 the upgrade is required, so the password never travels unencrypted.
            start_tls=True if settings.smtp_port == STARTTLS_PORT else None,
        )
    except (aiosmtplib.SMTPException, OSError) as error:
        raise RuntimeError(f"Failed to send '{subject}' email to {recipient}: {error}") from error
