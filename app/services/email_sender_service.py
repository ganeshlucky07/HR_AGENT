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
    """Send an email using basic SMTP settings from environment variables."""
    api_key = os.getenv("RESEND_API_KEY")
    from_email = (
        os.getenv("RESEND_FROM_EMAIL")
        or os.getenv("HR_EMAIL_FROM")
        or "onboarding@resend.dev"
    )

    logger.info(f"Attempting to send email to {to_email} from {from_email}")
    logger.debug(f"API key present: {bool(api_key)}")

    if not api_key:
        logger.error("RESEND_API_KEY environment variable is not configured")
        return {
            "success": False,
            "message": "RESEND_API_KEY environment variable is not configured on the server. Please add it in Render Dashboard.",
        }

    try:
        response = requests.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": from_email,
                "to": [to_email],
                "subject": subject,
                "text": body,
            },
            timeout=10,
        )
        response.raise_for_status()
        logger.info(f"Email sent successfully to {to_email}")
    except Exception as exc:  # noqa: BLE001
        # Try to extract a helpful error message from Resend's JSON response.
        extra = ""
        try:
            data = response.json()
            if isinstance(data, dict) and "error" in data:
                err = data["error"]
                if isinstance(err, dict):
                    detail = err.get("message") or err.get("name") or str(err)
                else:
                    detail = str(err)
                extra = f" | Resend: {detail}"
        except Exception:  # noqa: BLE001
            pass
        logger.error(f"Failed to send email to {to_email}: {exc}{extra}")
        return {"success": False, "message": f"Failed to send email: {exc}{extra}"}

    return {"success": True, "message": "Email sent successfully."}
