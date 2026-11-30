import smtplib
from email.message import EmailMessage

from app.core.config import settings


def send_reset_email(to: str, link: str) -> None:
    if not settings.SMTP_HOST:
        print(f"\n[DEV] Lien de réinitialisation pour {to} :\n{link}\n")
        return

    msg = EmailMessage()
    msg["Subject"] = "StockJuste - Réinitialisation du mot de passe"
    msg["From"] = settings.SMTP_FROM or settings.SMTP_USER
    msg["To"] = to
    msg.set_content(
        "Bonjour,\n\n"
        f"Pour choisir un nouveau mot de passe, ouvrez ce lien (valable {settings.RESET_TOKEN_EXPIRE_MINUTES} minutes) :\n"
        f"{link}\n\n"
        "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message."
    )
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
            s.starttls()
            s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            s.send_message(msg)
    except Exception as exc:
        print(f"[MAIL] Échec d'envoi : {exc}")