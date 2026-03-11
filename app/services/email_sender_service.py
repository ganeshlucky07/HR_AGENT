import logging
import os
from typing import Dict

import requests


logger = logging.getLogger(__name__)

_SMTP_CONFIG_OVERRIDE: Dict[str, object] | None = None


def set_smtp_config(
    host: str,
    port: int,
    username: str,
    password: str,
    use_tls: bool = True,
) -> None:
    """Set SMTP configuration in memory for the current server process."""
    global _SMTP_CONFIG_OVERRIDE
    _SMTP_CONFIG_OVERRIDE = {
        "host": host,
        "port": int(port),
        "username": username,
        "password": password,
        "use_tls": bool(use_tls),
    }


def _load_smtp_config() -> Dict[str, object]:
    # Prefer runtime override set via set_smtp_config, then fall back to env vars.
    if _SMTP_CONFIG_OVERRIDE is not None:
        return _SMTP_CONFIG_OVERRIDE

    host = os.getenv("HR_SMTP_HOST")
    port_str = os.getenv("HR_SMTP_PORT")
    username = os.getenv("HR_SMTP_USERNAME")
    password = os.getenv("HR_SMTP_PASSWORD")
    use_tls_raw = os.getenv("HR_SMTP_USE_TLS", "true").lower()
    use_tls = use_tls_raw in {"1", "true", "yes", "y"}

    if not host or not port_str or not username or not password:
        raise RuntimeError(
            "SMTP settings are not configured. Set them in the UI or via "
            "environment variables HR_SMTP_HOST, HR_SMTP_PORT, HR_SMTP_USERNAME, "
            "HR_SMTP_PASSWORD."
        )

    try:
        port = int(port_str)
    except ValueError as exc:
        raise RuntimeError("HR_SMTP_PORT must be an integer.") from exc

    return {
        "host": host,
        "port": port,
        "username": username,
        "password": password,
        "use_tls": use_tls,
    }


def send_email_smtp(to_email: str, subject: str, body: str) -> Dict[str, object]:
    """Send an email using SendGrid API."""
    api_key = os.getenv("SENDGRID_API_KEY")
    from_email = os.getenv("SENDGRID_FROM_EMAIL", "noreply@example.com")

    logger.info(f"Attempting to send email to {to_email} from {from_email}")
    logger.debug(f"SendGrid API key present: {bool(api_key)}")

    if not api_key:
        logger.error("SENDGRID_API_KEY environment variable is not configured")
        return {
            "success": False,
            "message": "SENDGRID_API_KEY environment variable is not configured on the server. Please add it in Render Dashboard.",
        }

    try:
        response = requests.post(
            "https://api.sendgrid.com/v3/mail/send",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "personalizations": [{"to": [{"email": to_email}]}],
                "from": {"email": from_email},
                "subject": subject,
                "content": [{"type": "text/plain", "value": body}],
            },
            timeout=10,
        )
        response.raise_for_status()
        logger.info(f"Email sent successfully to {to_email}")
    except Exception as exc:  # noqa: BLE001
        extra = ""
        try:
            data = response.json()
            if isinstance(data, dict) and "errors" in data:
                errors = data["errors"]
                if errors:
                    detail = errors[0].get("message", str(errors[0]))
                    extra = f" | SendGrid: {detail}"
        except Exception:  # noqa: BLE001
            pass
        logger.error(f"Failed to send email to {to_email}: {exc}{extra}")
        return {"success": False, "message": f"Failed to send email: {exc}{extra}"}

    return {"success": True, "message": "Email sent successfully."}
