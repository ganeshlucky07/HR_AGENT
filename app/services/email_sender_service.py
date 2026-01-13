import os
import smtplib
from email.message import EmailMessage
from typing import Dict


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
    try:
        cfg = _load_smtp_config()
    except RuntimeError as exc:
        return {"success": False, "message": str(exc)}

    msg = EmailMessage()
    msg["From"] = cfg["username"]
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=10) as server:
            if cfg["use_tls"]:
                server.starttls()
            server.login(cfg["username"], cfg["password"])
            server.send_message(msg)
    except Exception as exc:  # noqa: BLE001
        return {"success": False, "message": f"Failed to send email: {exc}"}

    return {"success": True, "message": "Email sent successfully."}
