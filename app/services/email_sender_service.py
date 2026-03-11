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
    """Send an email using SMTP settings from user config or environment variables.
    
    If SMTP fails due to network restrictions (e.g., Render free tier blocks port 587),
    falls back to Resend API which uses HTTPS (port 443) and is not blocked.
    """
    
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

    except (smtplib.SMTPException, OSError) as e:
        error_msg = str(e)
        logger.warning(f"SMTP failed ({error_msg}), attempting Resend API fallback...")
        
        # Check if this is a network error (common on Render free tier)
        is_network_error = any(err in error_msg.lower() for err in [
            "network is unreachable", "errno 101", "connection refused",
            "no route to host", "timed out"
        ])
        
        if is_network_error:
            logger.info("Network error detected - falling back to Resend API (uses HTTPS, not blocked)")
            return _send_email_resend(to_email, subject, body, from_email)
        
        # Not a network error, return SMTP error
        if isinstance(e, smtplib.SMTPAuthenticationError):
            return {"success": False, "message": f"Authentication failed. Check SMTP_USERNAME and SMTP_PASSWORD. Error: {e}"}
        return {"success": False, "message": f"SMTP error: {e}"}
    except Exception as e:
        logger.error(f"Failed to send email via SMTP: {e}")
        return {"success": False, "message": f"Failed to send email: {e}"}


def _send_email_resend(to_email: str, subject: str, body: str, from_email: str | None = None) -> Dict[str, object]:
    """Fallback to Resend API when SMTP is blocked (uses HTTPS, not restricted)."""
    api_key = os.getenv("RESEND_API_KEY")
    if not api_key:
        logger.error("RESEND_API_KEY not configured - cannot send email")
        return {
            "success": False,
            "message": "SMTP blocked by network (Render free tier). Please add RESEND_API_KEY to Render environment variables for email fallback.",
        }
    
    # Use configured from_email or fall back to onboarding@resend.dev (Resend's default)
    sender = from_email or os.getenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")
    
    try:
        response = requests.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": sender,
                "to": [to_email],
                "subject": subject,
                "text": body,
            },
            timeout=30,
        )
        response.raise_for_status()
        
        result = response.json()
        logger.info(f"Email sent successfully via Resend API to {to_email}, id={result.get('id')}")
        return {
            "success": True,
            "message": f"Email sent successfully via Resend API (fallback from blocked SMTP). Email ID: {result.get('id')}",
        }
    except requests.exceptions.HTTPError as e:
        logger.error(f"Resend API HTTP error: {e.response.text if e.response else e}")
        if e.response and e.response.status_code == 403:
            return {
                "success": False,
                "message": "Resend API: Domain not verified or recipient not allowed. On free tier, you can only send to your own verified email or use onboarding@resend.dev as sender.",
            }
        return {
            "success": False,
            "message": f"Resend API error: {e.response.text if e.response else str(e)}",
        }
    except Exception as e:
        logger.error(f"Resend API error: {e}")
        return {"success": False, "message": f"Failed to send email via Resend API: {e}"}
