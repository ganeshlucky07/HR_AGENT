from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import db_models
from app.models.schemas import InterviewCreate, InterviewWithEmailResponse
from app.services.email_service import generate_interview_email


router = APIRouter(
    prefix="/interviews",
    tags=["Interview Scheduling"],
)


@router.post(
    "/",
    response_model=InterviewWithEmailResponse,
    summary="Create an interview and generate a candidate email",
    description=(
        "Stores interview details in SQLite and returns a ready-to-send "
        "interview invitation email."
    ),
)
def create_interview(
    request: InterviewCreate,
    db: Session = Depends(get_db),
) -> InterviewWithEmailResponse:
    interview = db_models.Interview(
        candidate_name=request.candidate_name,
        candidate_email=request.candidate_email,
        role=request.role,
        interview_datetime=request.interview_datetime,
        interview_type=request.interview_type,
        location=request.location,
        notes=request.notes,
    )
    db.add(interview)
    db.commit()
    db.refresh(interview)

    subject, body = generate_interview_email(
        candidate_name=request.candidate_name,
        role=request.role,
        interview_datetime=request.interview_datetime,
        interview_type=request.interview_type,
        location=request.location,
    )

    return InterviewWithEmailResponse(
        id=interview.id,
        candidate_name=interview.candidate_name,
        candidate_email=interview.candidate_email,
        role=interview.role,
        interview_datetime=interview.interview_datetime,
        interview_type=interview.interview_type,
        location=interview.location,
        notes=interview.notes,
        created_at=interview.created_at,
        email_subject=subject,
        email_body=body,
    )
