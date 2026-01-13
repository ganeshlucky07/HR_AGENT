from io import BytesIO
from pathlib import Path
from typing import List
from uuid import uuid4

from docx import Document
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pypdf import PdfReader
from sqlalchemy import func
from sqlalchemy.orm import Session
from starlette.status import HTTP_201_CREATED, HTTP_400_BAD_REQUEST, HTTP_401_UNAUTHORIZED, HTTP_404_NOT_FOUND
from shutil import copyfileobj

from app.database.session import get_db
from app.models import db_models
from app.models.schemas import (
    CandidateShortlistRead,
    JobApplicationRead,
    JobPostingCreate,
    JobPostingRead,
    JobPostingUpdate,
)
from app.services.auth_service import get_user_id_from_session_token
from app.services.resume_service import score_resume_against_job


UPLOAD_ROOT = Path(__file__).resolve().parent.parent / "uploads"
RESUME_UPLOAD_DIR = UPLOAD_ROOT / "resumes"
RESUME_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _require_authenticated_user_id(request: Request) -> int:
    """Return the authenticated user ID from the session cookie or raise 401."""

    token = request.cookies.get("session_token")
    user_id = get_user_id_from_session_token(token) if token else None
    if not user_id:
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    return user_id


def _extract_resume_text_from_file(path: Path) -> str:
    """Extract text from a stored resume file.

    Mirrors the behavior of text_extraction_service, but operates on files
    already saved on disk instead of UploadFile objects.
    """

    if not path.is_file():
        return ""

    data = path.read_bytes()
    if not data:
        return ""

    ext = path.suffix.lower().lstrip(".")

    if ext == "txt":
        return data.decode("utf-8", errors="ignore")

    if ext == "pdf":
        reader = PdfReader(BytesIO(data))
        texts = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(texts)

    if ext == "docx":
        document = Document(BytesIO(data))
        paragraphs = [p.text for p in document.paragraphs]
        return "\n".join(paragraphs)

    # Unsupported types: return empty string so they naturally score 0.
    return ""


router = APIRouter(
    prefix="/jobs",
    tags=["Job Postings"],
)


@router.get(
    "/",
    response_model=List[JobPostingRead],
    summary="List job postings",
)
def list_jobs(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> List[JobPostingRead]:
    query = (
        db.query(db_models.JobPosting)
        .order_by(db_models.JobPosting.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    jobs = query.all()

    if not jobs:
        return []

    job_ids = [job.id for job in jobs]
    counts = (
        db.query(db_models.JobApplication.job_posting_id, func.count(db_models.JobApplication.id))
        .filter(db_models.JobApplication.job_posting_id.in_(job_ids))
        .group_by(db_models.JobApplication.job_posting_id)
        .all()
    )
    count_map = {job_id: int(count) for job_id, count in counts}

    # Attach applications_count dynamically so Pydantic can include it in the response.
    for job in jobs:
        setattr(job, "applications_count", count_map.get(job.id, 0))

    return jobs


@router.get(
    "/mine",
    response_model=List[JobPostingRead],
    summary="List job postings owned by the current user (HR)",
)
def list_my_jobs(
    request: Request,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> List[JobPostingRead]:
    """Return only the job postings created by the logged-in user.

    This is used by the HR job posting UI so each HR sees only their own
    postings, while the public /jobs/ endpoint remains global for applicants.
    """

    user_id = _require_authenticated_user_id(request)

    owner_subq = (
        db.query(db_models.JobPostingOwner.job_posting_id)
        .filter(db_models.JobPostingOwner.owner_user_id == user_id)
        .subquery()
    )

    query = (
        db.query(db_models.JobPosting)
        .filter(db_models.JobPosting.id.in_(owner_subq))
        .order_by(db_models.JobPosting.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    jobs = query.all()

    if not jobs:
        return []

    job_ids = [job.id for job in jobs]
    counts = (
        db.query(db_models.JobApplication.job_posting_id, func.count(db_models.JobApplication.id))
        .filter(db_models.JobApplication.job_posting_id.in_(job_ids))
        .group_by(db_models.JobApplication.job_posting_id)
        .all()
    )
    count_map = {job_id: int(count) for job_id, count in counts}

    for job in jobs:
        setattr(job, "applications_count", count_map.get(job.id, 0))

    return jobs


@router.post(
    "/",
    response_model=JobPostingRead,
    summary="Create a job posting",
)
def create_job(
    request: JobPostingCreate,
    http_request: Request,
    db: Session = Depends(get_db),
) -> JobPostingRead:
    user_id = _require_authenticated_user_id(http_request)

    job = db_models.JobPosting(
        title=request.title,
        location=request.location,
        job_type=request.job_type,
        description=request.description,
        status=request.status or "open",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # Record ownership so this posting is only visible/manageable to this HR
    # user in the job posting UI.
    owner = db_models.JobPostingOwner(job_posting_id=job.id, owner_user_id=user_id)
    db.add(owner)
    db.commit()
    return job


@router.get(
    "/{job_id}",
    response_model=JobPostingRead,
    summary="Get a single job posting",
)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
) -> JobPostingRead:
    job = db.query(db_models.JobPosting).get(job_id)
    if not job:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.put(
    "/{job_id}",
    response_model=JobPostingRead,
    summary="Update a job posting",
)
def update_job(
    job_id: int,
    request: JobPostingUpdate,
    http_request: Request,
    db: Session = Depends(get_db),
) -> JobPostingRead:
    user_id = _require_authenticated_user_id(http_request)

    job = db.query(db_models.JobPosting).get(job_id)
    if not job:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Job not found")

    owner = (
        db.query(db_models.JobPostingOwner)
        .filter(
            db_models.JobPostingOwner.job_posting_id == job_id,
            db_models.JobPostingOwner.owner_user_id == user_id,
        )
        .first()
    )
    if not owner:
        # Hide existence of jobs owned by other users
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Job not found")

    data = request.dict(exclude_unset=True)
    for field, value in data.items():
        if field == "job_type":
            setattr(job, field, value)
        elif hasattr(job, field):
            setattr(job, field, value)

    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.delete(
    "/{job_id}",
    summary="Delete a job posting",
)
def delete_job(
    job_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    user_id = _require_authenticated_user_id(request)

    job = db.query(db_models.JobPosting).get(job_id)
    if not job:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Job not found")

    owner = (
        db.query(db_models.JobPostingOwner)
        .filter(
            db_models.JobPostingOwner.job_posting_id == job_id,
            db_models.JobPostingOwner.owner_user_id == user_id,
        )
        .first()
    )
    if not owner:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Job not found")

    db.delete(job)
    db.commit()
    return {"success": True}


@router.post(
    "/{job_id}/apply",
    status_code=HTTP_201_CREATED,
    summary="Apply to a job posting with a resume upload",
)
async def apply_to_job(
    job_id: int,
    request: Request,
    name: str = Form(..., description="Candidate full name."),
    email: str = Form(..., description="Candidate email address."),
    resume: UploadFile = File(..., description="Candidate resume file (PDF, DOCX, or TXT)."),
    db: Session = Depends(get_db),
) -> dict:
    """Store a job application for the authenticated user.

    The candidate's email is taken from the logged-in user; they do not need
    to re-enter it on the job application page.
    """

    _require_authenticated_user_id(request)

    job = db.query(db_models.JobPosting).get(job_id)
    if not job or job.status == "closed":
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Job not found")

    # Persist the uploaded resume file on disk.
    original_name = resume.filename or "resume"
    suffix = Path(original_name).suffix or ".bin"
    unique_name = f"job{job_id}_{uuid4().hex}{suffix}"
    dest_path = (RESUME_UPLOAD_DIR / unique_name).resolve()

    RESUME_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    with dest_path.open("wb") as out_file:
        copyfileobj(resume.file, out_file)

    application = db_models.JobApplication(
        job_posting_id=job_id,
        candidate_name=(name or "").strip() or None,
        candidate_email=(email or "").strip(),
        resume_filename=unique_name,
    )
    db.add(application)
    db.commit()

    return {"success": True}


@router.get(
    "/{job_id}/applications",
    response_model=List[JobApplicationRead],
    summary="List applications for a job posting",
)
def list_job_applications(
    job_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> List[JobApplicationRead]:
    user_id = _require_authenticated_user_id(request)

    job = db.query(db_models.JobPosting).get(job_id)
    if not job:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Job not found")

    owner = (
        db.query(db_models.JobPostingOwner)
        .filter(
            db_models.JobPostingOwner.job_posting_id == job_id,
            db_models.JobPostingOwner.owner_user_id == user_id,
        )
        .first()
    )
    if not owner:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Job not found")

    applications = (
        db.query(db_models.JobApplication)
        .filter(db_models.JobApplication.job_posting_id == job_id)
        .order_by(db_models.JobApplication.created_at.desc())
        .all()
    )
    return applications


@router.get(
    "/applications/resume/{filename}",
    summary="Download a stored resume for a job application",
)
def download_application_resume(
    filename: str,
    request: Request,
    db: Session = Depends(get_db),
) -> FileResponse:
    user_id = _require_authenticated_user_id(request)

    # Ensure this resume belongs to a job owned by the current user.
    application = (
        db.query(db_models.JobApplication)
        .filter(db_models.JobApplication.resume_filename == filename)
        .first()
    )
    if not application:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Resume not found")

    owner = (
        db.query(db_models.JobPostingOwner)
        .filter(
            db_models.JobPostingOwner.job_posting_id == application.job_posting_id,
            db_models.JobPostingOwner.owner_user_id == user_id,
        )
        .first()
    )
    if not owner:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Resume not found")

    safe_path = (RESUME_UPLOAD_DIR / filename).resolve()
    base = RESUME_UPLOAD_DIR.resolve()
    if not str(safe_path).startswith(str(base)) or not safe_path.is_file():
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Resume not found")

    return FileResponse(str(safe_path), filename=filename)


@router.get(
    "/candidates/shortlisted",
    response_model=List[CandidateShortlistRead],
    summary="List shortlisted candidates across all jobs (score >= 70%)",
)
def list_shortlisted_candidates(
    request: Request,
    db: Session = Depends(get_db),
) -> List[CandidateShortlistRead]:
    """Return applicants whose resume score against the job description is >= 70.

    For simplicity, this recomputes scores on the fly using the stored resume
    files and the saved job descriptions for each posting.
    """

    user_id = _require_authenticated_user_id(request)

    # Restrict to jobs owned by this user.
    owned_job_rows = (
        db.query(db_models.JobPostingOwner)
        .filter(db_models.JobPostingOwner.owner_user_id == user_id)
        .all()
    )
    owned_job_ids = {row.job_posting_id for row in owned_job_rows}
    if not owned_job_ids:
        return []

    # Load applications only for the owned jobs.
    apps = (
        db.query(db_models.JobApplication)
        .filter(db_models.JobApplication.job_posting_id.in_(owned_job_ids))
        .all()
    )
    if not apps:
        return []

    # Preload job postings by ID (for owned jobs only).
    job_ids = {app.job_posting_id for app in apps}
    jobs = (
        db.query(db_models.JobPosting)
        .filter(db_models.JobPosting.id.in_(job_ids))
        .all()
    )
    job_map = {job.id: job for job in jobs}

    shortlisted: List[CandidateShortlistRead] = []

    for app_obj in apps:
        job = job_map.get(app_obj.job_posting_id)
        if not job or not job.description:
            continue

        resume_path = (RESUME_UPLOAD_DIR / app_obj.resume_filename).resolve()
        base = RESUME_UPLOAD_DIR.resolve()
        if not str(resume_path).startswith(str(base)) or not resume_path.is_file():
            continue

        resume_text = _extract_resume_text_from_file(resume_path)
        if not resume_text:
            continue

        scoring = score_resume_against_job(
            resume_text=resume_text,
            job_description=job.description or "",
            extra_keywords=None,
        )
        score = float(scoring.get("skill_match_percent") or 0.0)
        if score < 70.0:
            continue

        shortlisted.append(
            CandidateShortlistRead(
                application_id=app_obj.id,
                job_posting_id=job.id,
                job_title=job.title,
                job_description=job.description,
                candidate_name=getattr(app_obj, "candidate_name", None),
                candidate_email=app_obj.candidate_email,
                score=score,
                resume_filename=app_obj.resume_filename,
                applied_at=app_obj.created_at,
            )
        )

    # Sort by score descending, then most recent application first.
    shortlisted.sort(key=lambda c: (c.score, c.applied_at), reverse=True)
    return shortlisted


@router.delete(
    "/applications/{application_id}",
    summary="Delete a candidate application for an owned job",
)
def delete_job_application(
    application_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    user_id = _require_authenticated_user_id(request)

    application = db.query(db_models.JobApplication).get(application_id)
    if not application:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Application not found")

    owner = (
        db.query(db_models.JobPostingOwner)
        .filter(
            db_models.JobPostingOwner.job_posting_id == application.job_posting_id,
            db_models.JobPostingOwner.owner_user_id == user_id,
        )
        .first()
    )
    if not owner:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Application not found")

    resume_path = (RESUME_UPLOAD_DIR / application.resume_filename).resolve()
    base = RESUME_UPLOAD_DIR.resolve()
    try:
        if str(resume_path).startswith(str(base)) and resume_path.is_file():
            resume_path.unlink()
    except OSError:
        pass

    db.delete(application)
    db.commit()

    return {"success": True}
