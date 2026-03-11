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


def send_email_smtp(
    to_email: str,
    subject: str,
    body: str,
    user_smtp_config: Dict[str, object] | None = None,
) -> Dict[str, object]:
    """Send an email using SMTP settings from user config or environment variables."""
    
    # Use user-specific SMTP config if provided, otherwise fall back to env vars
    if user_smtp_config:
        host = user_smtp_config.get("host")
        port = user_smtp_config.get("port")
        username = user_smtp_config.get("username")
        password = user_smtp_config.get("password")
        from_email = user_smtp_config.get("from_email", username)
        use_tls = user_smtp_config.get("use_tls", True)
        config_source = "user"
    else:
        host = os.getenv("SMTP_HOST")
        port_str = os.getenv("SMTP_PORT")
        username = os.getenv("SMTP_USERNAME")
        password = os.getenv("SMTP_PASSWORD")
        from_email = os.getenv("SMTP_FROM_EMAIL", username)
        use_tls_raw = os.getenv("SMTP_USE_TLS", "true").lower()
        use_tls = use_tls_raw in {"1", "true", "yes", "y"}
        config_source = "env"
        
        try:
            port = int(port_str) if port_str else None
        except ValueError:
            port = None

    logger.info(f"Attempting to send email to {to_email} from {from_email} (using {config_source} config)")
    logger.debug(f"SMTP configured: host={host}, port={port}, user={username}")

    if not all([host, port, username, password]):
        logger.error("SMTP settings are not fully configured")
        if config_source == "user":
            return {
                "success": False,
                "message": "Your SMTP settings are incomplete. Please configure your email settings in your profile.",
            }
        else:
            return {
                "success": False,
                "message": "SMTP settings are not configured. Please set SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD in Render Dashboard or configure your personal email settings.",
            }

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
