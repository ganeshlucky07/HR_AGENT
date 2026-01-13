from fastapi import APIRouter

from app.models.schemas import (
    GeneratedEmailResponse,
    OfferLetterRequest,
    RejectionEmailRequest,
    SendEmailRequest,
    SendEmailResponse,
    SMTPConfigRequest,
    SMTPConfigResponse,
)
from app.services.email_service import (
    generate_offer_letter_email,
    generate_rejection_email,
)
from app.services.email_sender_service import send_email_smtp, set_smtp_config


router = APIRouter(
    prefix="/emails",
    tags=["HR Email Automation"],
)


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
    summary="Configure SMTP settings for sending emails",
)
def configure_smtp(request: SMTPConfigRequest) -> SMTPConfigResponse:
    """Store SMTP settings in memory for sending emails from this server."""
    set_smtp_config(
        host=request.host,
        port=request.port,
        username=request.username,
        password=request.password,
        use_tls=request.use_tls,
    )
    return SMTPConfigResponse(
        success=True,
        message="SMTP settings saved for this server process.",
    )


@router.post(
    "/send",
    response_model=SendEmailResponse,
    summary="Send an email to a recipient via SMTP",
)
def send_email(request: SendEmailRequest) -> SendEmailResponse:
    """Send an email using SMTP configuration from environment variables."""
    result = send_email_smtp(
        to_email=request.to_email,
        subject=request.subject,
        body=request.body,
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
