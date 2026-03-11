from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.models.db_models import User


_PBKDF2_ITERATIONS = 100_000
_SESSION_SECRET = b"hr-demo-session-secret-change-me"  # demo only


def _b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _b64decode(data: str) -> bytes:
    return base64.b64decode(data.encode("ascii"))


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random salt."""
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"{_b64encode(salt)}:{_b64encode(dk)}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        salt_b64, hash_b64 = hashed_password.split(":", 1)
        salt = _b64decode(salt_b64)
        stored = _b64decode(hash_b64)
    except Exception:  # noqa: BLE001
        return False

    new_hash = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        salt,
        _PBKDF2_ITERATIONS,
    )
    return hmac.compare_digest(new_hash, stored)


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == email).first()


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()


def create_user(db: Session, email: str, password: str) -> User:
    existing = get_user_by_email(db, email)
    if existing is not None:
        raise ValueError("Email already registered")

    user = User(
        email=email,
        hashed_password=hash_password(password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    user = get_user_by_email(db, email)
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def create_reset_token(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    user.reset_token = token
    user.reset_token_expires_at = datetime.utcnow() + timedelta(hours=1)
    db.add(user)
    db.commit()
    db.refresh(user)
    return token


def reset_password(db: Session, email: str, token: str, new_password: str) -> bool:
    user = get_user_by_email(db, email)
    if user is None or not user.reset_token:
        return False
    if user.reset_token != token:
        return False
    if user.reset_token_expires_at and user.reset_token_expires_at < datetime.utcnow():
        return False

    user.hashed_password = hash_password(new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    db.add(user)
    db.commit()
    return True


def create_session_token(user_id: int, hours: int = 12) -> str:
    """Create a signed session token with an expiry timestamp.

    The token format is a URL-safe base64-encoded string containing
    "user_id:exp:signature" where signature is an HMAC-SHA256 of
    "user_id:exp" using a static secret.
    """

    expires_at = datetime.utcnow() + timedelta(hours=hours)
    exp_ts = int(expires_at.timestamp())
    payload = f"{user_id}:{exp_ts}".encode("utf-8")
    sig = hmac.new(_SESSION_SECRET, payload, hashlib.sha256).hexdigest()
    token_raw = f"{user_id}:{exp_ts}:{sig}".encode("utf-8")
    return base64.urlsafe_b64encode(token_raw).decode("ascii")


def get_user_id_from_session_token(token: str) -> Optional[int]:
    """Validate a session token and return the embedded user ID if valid."""

    try:
        token_raw = base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8")
        user_id_str, exp_str, sig = token_raw.split(":", 2)
        payload = f"{user_id_str}:{exp_str}".encode("utf-8")
        expected_sig = hmac.new(_SESSION_SECRET, payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected_sig, sig):
            return None

        exp_ts = int(exp_str)
        if exp_ts < int(datetime.utcnow().timestamp()):
            return None

        return int(user_id_str)
    except Exception:  # noqa: BLE001
        return None
