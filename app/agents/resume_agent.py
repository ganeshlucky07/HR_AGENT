from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from starlette.status import HTTP_400_BAD_REQUEST

from app.models.schemas import ResumeScreenResponse
from app.services.resume_service import score_resume_against_job
from app.services.text_extraction_service import extract_text_from_upload


router = APIRouter(
    prefix="/resume",
    tags=["Resume Screening"],
)


@router.post(
    "/screen",
    response_model=ResumeScreenResponse,
    summary="Screen a resume against a job description",
    description=(
        "Upload a resume and provide a job description to compute a simple "
        "keyword-based skill match score."
    ),
)
async def screen_resume(
    job_description: str = Form(..., description="Full job description text."),
    keywords: Optional[str] = Form(
        None,
        description="Optional comma-separated list of important skills or keywords.",
    ),
    resume: UploadFile = File(
        ..., description="Candidate resume file (PDF, DOCX, or TXT)."
    ),
) -> ResumeScreenResponse:
    if not job_description.strip():
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Job description cannot be empty.",
        )

    resume_text = await extract_text_from_upload(resume)

    # To ensure consistency with the background candidate shortlisting logic,
    # we intentionally ignore any extra keywords here and rely solely on the
    # job description's skills section for keyword extraction. This makes the
    # percentage shown in Resume Screening match what is used for candidates.
    scoring = score_resume_against_job(
        resume_text=resume_text,
        job_description=job_description,
        extra_keywords=None,
    )

    return ResumeScreenResponse(
        job_description=job_description,
        skill_match_percent=scoring["skill_match_percent"],
        matched_keywords=scoring["matched_keywords"],
        missing_keywords=scoring["missing_keywords"],
        final_score=scoring["final_score"],
    )
