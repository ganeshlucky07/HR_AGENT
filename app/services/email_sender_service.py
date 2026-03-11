import logging
import os
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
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

    host = os.getenv("SMTP_HOST")
    port_str = os.getenv("SMTP_PORT")
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    use_tls_raw = os.getenv("SMTP_USE_TLS", "true").lower()
    use_tls = use_tls_raw in {"1", "true", "yes", "y"}

    if not host or not port_str or not username or not password:
        raise RuntimeError(
            "SMTP settings are not configured. Set them in the UI or via "
            "environment variables SMTP_HOST, SMTP_PORT, SMTP_USERNAME, "
            "SMTP_PASSWORD."
        )

    try:
        port = int(port_str)
    except ValueError as exc:
        raise RuntimeError("SMTP_PORT must be an integer.") from exc

    return {
        "host": host,
        "port": port,
        "username": username,
        "password": password,
        "use_tls": use_tls,
    }


def send_email_smtp(to_email: str, subject: str, body: str) -> Dict[str, object]:
    """Send an email using SMTP settings from environment variables."""
    host = os.getenv("SMTP_HOST")
    port_str = os.getenv("SMTP_PORT")
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    from_email = os.getenv("SMTP_FROM_EMAIL", username)
    use_tls_raw = os.getenv("SMTP_USE_TLS", "true").lower()
    use_tls = use_tls_raw in {"1", "true", "yes", "y"}

    logger.info(f"Attempting to send email to {to_email} from {from_email}")
    logger.debug(f"SMTP configured: host={host}, port={port_str}, user={username}")

    if not all([host, port_str, username, password]):
        logger.error("SMTP settings are not fully configured")
        return {
            "success": False,
            "message": "SMTP settings are not configured. Please set SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD in Render Dashboard.",
        }

    try:
        port = int(port_str)
    except ValueError:
        logger.error("SMTP_PORT must be an integer")
        return {"success": False, "message": "SMTP_PORT must be an integer."}

    try:
        msg = MIMEMultipart()
        msg['From'] = from_email
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))

        if use_tls:
            context = ssl.create_default_context()
            with smtplib.SMTP(host, port) as server:
                server.starttls(context=context)
                server.login(username, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port) as server:
                server.login(username, password)
                server.send_message(msg)

        logger.info(f"Email sent successfully to {to_email}")
        return {"success": True, "message": "Email sent successfully."}

    except smtplib.SMTPAuthenticationError as e:
        logger.error(f"SMTP Authentication failed: {e}")
        return {"success": False, "message": f"Authentication failed. Check SMTP_USERNAME and SMTP_PASSWORD. Error: {e}"}
    except smtplib.SMTPException as e:
        logger.error(f"SMTP error: {e}")
        return {"success": False, "message": f"SMTP error: {e}"}
    except Exception as e:
        logger.error(f"Failed to send email: {e}")
        return {"success": False, "message": f"Failed to send email: {e}"}
