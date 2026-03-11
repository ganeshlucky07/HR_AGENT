from fastapi import APIRouter, Request, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.db_models import User
from app.models.schemas import (
    GeneratedEmailResponse,
    OfferLetterRequest,
    RejectionEmailRequest,
    SendEmailRequest,
    SendEmailResponse,
    SMTPConfigRequest,
    SMTPConfigResponse,
)
from app.services.auth_service import get_user_id_from_session_token, get_user_by_id
from app.services.email_service import (
    generate_offer_letter_email,
    generate_rejection_email,
)
from app.services.email_sender_service import send_email_smtp


router = APIRouter(
    prefix="/emails",
    tags=["HR Email Automation"],
)


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    """Get the current user from session cookie."""
    token = request.cookies.get("session_token")
    if not token:
        return None
    user_id = get_user_id_from_session_token(token)
    if not user_id:
        return None
    return get_user_by_id(db, user_id)


def get_user_smtp_config(user: User | None) -> dict | None:
    """Extract SMTP config from user if available."""
    if user and user.smtp_host and user.smtp_username:
        return {
            "host": user.smtp_host,
            "port": user.smtp_port,
            "username": user.smtp_username,
            "password": user.smtp_password,
            "from_email": user.smtp_from_email or user.smtp_username,
            "use_tls": user.smtp_use_tls if user.smtp_use_tls is not None else True,
        }
    return None


@router.post(
    "/offer-letter",
    response_model=GeneratedEmailResponse,
    summary="Generate an offer letter email",
)
def create_offer_letter(request: OfferLetterRequest) -> GeneratedEmailResponse:
    subject, body = generate_offer_letter_email(
        candidate_name=request.candidate_name,
        role=request.role,
        start_date=request.start_date,
        salary=request.salary,
        manager_name=request.manager_name,
        company_name=request.company_name,
    )
    return GeneratedEmailResponse(subject=subject, body=body)


@router.post(
    "/config",
    response_model=SMTPConfigResponse,
    summary="Configure personal SMTP settings",
)
def configure_smtp(
    request: SMTPConfigRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SMTPConfigResponse:
    """Store user's personal SMTP settings in the database."""
    if not current_user:
        return SMTPConfigResponse(
            success=False,
            message="You must be logged in to configure SMTP settings.",
        )
    
    # Save SMTP settings to user's profile
    current_user.smtp_host = request.host
    current_user.smtp_port = request.port
    current_user.smtp_username = request.username
    current_user.smtp_password = request.password
    current_user.smtp_from_email = request.username  # Use username as from_email by default
    current_user.smtp_use_tls = request.use_tls
    
    db.add(current_user)
    db.commit()
    
    return SMTPConfigResponse(
        success=True,
        message="Your SMTP settings have been saved. Emails will be sent using your email account.",
    )


@router.get(
    "/config",
    response_model=SMTPConfigResponse,
    summary="Get personal SMTP settings",
)
def get_smtp_config(
    current_user: User = Depends(get_current_user),
) -> SMTPConfigResponse:
    """Get user's saved SMTP configuration."""
    if not current_user:
        return SMTPConfigResponse(
            success=False,
            message="You must be logged in.",
        )
    
    if current_user.smtp_host:
        return SMTPConfigResponse(
            success=True,
            message=f"SMTP configured: {current_user.smtp_host}:{current_user.smtp_port} as {current_user.smtp_username}",
        )
    
    return SMTPConfigResponse(
        success=False,
        message="No SMTP settings configured. Please set up your email settings first.",
    )


@router.post(
    "/send",
    response_model=SendEmailResponse,
    summary="Send an email using user's SMTP configuration",
)
def send_email(
    request: SendEmailRequest,
    current_user: User = Depends(get_current_user),
) -> SendEmailResponse:
    """Send an email using the user's personal SMTP configuration."""
    
    # Get user's SMTP config or fall back to env vars
    user_smtp_config = get_user_smtp_config(current_user)
    
    result = send_email_smtp(
        to_email=request.to_email,
        subject=request.subject,
        body=request.body,
        user_smtp_config=user_smtp_config,
    )
    return SendEmailResponse(success=bool(result["success"]), message=str(result["message"]))


@router.post(
    "/rejection",
    response_model=GeneratedEmailResponse,
    summary="Generate a rejection email",
)
def create_rejection_email(
    request: RejectionEmailRequest,
) -> GeneratedEmailResponse:
    subject, body = generate_rejection_email(
        candidate_name=request.candidate_name,
        role=request.role,
        reason=request.reason,
        company_name=request.company_name,
    )
    return GeneratedEmailResponse(subject=subject, body=body)
