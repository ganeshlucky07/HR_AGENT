from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from starlette.status import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
)

from app.database.session import get_db
from app.models.schemas import (
    ForgotPasswordRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
)
from app.services import auth_service


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


COOKIE_NAME = "session_token"
COOKIE_MAX_AGE = 60 * 60 * 12  # 12 hours


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=COOKIE_MAX_AGE,
    )


@router.post(
    "/signup",
    status_code=HTTP_201_CREATED,
    summary="Sign up with Gmail address and password",
)
def signup(
    request: UserCreate,
    db: Session = Depends(get_db),
) -> Dict[str, str]:
    # Require Gmail address to match your requirement
    if not request.email.lower().endswith("@gmail.com"):
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Please sign up using a Gmail address (example@gmail.com)",
        )

    try:
        auth_service.create_user(db=db, email=request.email, password=request.password)
    except ValueError as exc:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return {"success": "true", "message": "Account created. Please log in."}


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=HTTP_200_OK,
    summary="Login with Gmail address and password",
)
def login(
    request: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    if not request.email.lower().endswith("@gmail.com"):
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Please login using a Gmail address (example@gmail.com)",
        )

    user = auth_service.authenticate_user(db=db, email=request.email, password=request.password)
    if user is None:
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = auth_service.create_session_token(user_id=user.id)
    _set_session_cookie(response, token)
    return TokenResponse(access_token=token)


@router.post(
    "/logout",
    status_code=HTTP_200_OK,
    summary="Logout and clear session cookie",
)
def logout(response: Response) -> Dict[str, bool]:
    response.delete_cookie(COOKIE_NAME)
    return {"success": True}


@router.post(
    "/forgot-password",
    status_code=HTTP_200_OK,
    summary="Request a password reset token",
)
def forgot_password(
    request: ForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> Dict[str, str]:
    # For demo: generate a reset token and return it in the response instead
    # of sending an email. You can plug this into SMTP later if desired.
    user = auth_service.get_user_by_email(db=db, email=request.email)
    if not user:
        # Do not reveal whether the email exists; behave as if success.
        return {"success": "true", "message": "If this email exists, a reset code was generated."}

    token = auth_service.create_reset_token(db=db, user=user)
    return {
        "success": "true",
        "message": "A reset code was generated (demo mode).",
        "reset_token": token,
    }


@router.post(
    "/reset-password",
    status_code=HTTP_200_OK,
    summary="Reset password using email + reset token",
)
def reset_password(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> Dict[str, str]:
    ok = auth_service.reset_password(
        db=db,
        email=request.email,
        token=request.token,
        new_password=request.new_password,
    )
    if not ok:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        )

    return {"success": "true", "message": "Password reset successful. You can now log in."}
