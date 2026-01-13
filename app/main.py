from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse

from app.database.session import init_db
from app.agents.resume_agent import router as resume_router
from app.agents.interview_agent import router as interview_router
from app.agents.email_agent import router as email_router
from app.agents.hr_chatbot_agent import router as hr_chatbot_router
from app.agents.job_posting_agent import router as job_posting_router
from app.agents.auth_agent import router as auth_router
from app.services.auth_service import get_user_id_from_session_token


app = FastAPI(
    title="HR AI Workflow Automation Agent",
    description=(
        "Lightweight HR automation API with resume screening, "
        "interview scheduling, email templates, and an HR chatbot backed by FAISS."
    ),
    version="0.1.0",
)


BASE_DIR = Path(__file__).resolve().parent


@app.on_event("startup")
def on_startup() -> None:
    """Initialize database tables on application startup."""
    init_db()


@app.get("/", tags=["Health"], summary="Health check")
def read_root() -> dict:
    """Simple health endpoint to verify that the API is running."""
    return {"status": "ok", "message": "HR AI Workflow Automation Agent running"}


@app.get("/debug-ui", tags=["Debug"], include_in_schema=False)
def debug_ui() -> dict:
    """Return information about frontend HTML paths to debug deployment issues."""

    login_path = BASE_DIR / "frontend" / "login.html"
    index_path = BASE_DIR / "frontend" / "index.html"
    applicant_path = BASE_DIR / "frontend" / "job_application.html"

    return {
        "base_dir": str(BASE_DIR),
        "login_path": str(login_path),
        "login_exists": login_path.exists(),
        "index_path": str(index_path),
        "index_exists": index_path.exists(),
        "applicant_path": str(applicant_path),
        "applicant_exists": applicant_path.exists(),
    }


@app.get("/ui", tags=["UI"], include_in_schema=False)
def get_ui(request: Request) -> FileResponse:
    """Serve the post-login choice page or the login page.

    If the session cookie is missing or invalid, serve the login page.
    If authenticated, serve the portal with the two options.
    """

    token = request.cookies.get("session_token")
    user_id = get_user_id_from_session_token(token) if token else None

    if not user_id:
        path = BASE_DIR / "frontend" / "login.html"
    else:
        path = BASE_DIR / "frontend" / "portal.html"

    return FileResponse(path)


@app.get("/ui/posting", tags=["UI"], include_in_schema=False)
def get_ui_posting(request: Request) -> FileResponse:
    """Serve the main HR dashboard (job posting side) when authenticated."""

    token = request.cookies.get("session_token")
    user_id = get_user_id_from_session_token(token) if token else None

    if not user_id:
        path = BASE_DIR / "frontend" / "login.html"
    else:
        path = BASE_DIR / "frontend" / "index.html"

    return FileResponse(path)


@app.get("/ui/applicant", tags=["UI"], include_in_schema=False)
def get_ui_applicant(request: Request) -> FileResponse:
    """Serve the job application view (open postings only) when authenticated."""

    token = request.cookies.get("session_token")
    user_id = get_user_id_from_session_token(token) if token else None

    if not user_id:
        path = BASE_DIR / "frontend" / "login.html"
    else:
        path = BASE_DIR / "frontend" / "job_application.html"

    return FileResponse(path)


@app.get("/login", tags=["UI"], include_in_schema=False)
def get_login_ui() -> FileResponse:
    """Explicit login page route."""
    path = BASE_DIR / "frontend" / "login.html"
    return FileResponse(path)


# Attach feature routers
app.include_router(resume_router)
app.include_router(interview_router)
app.include_router(email_router)
app.include_router(hr_chatbot_router)
app.include_router(job_posting_router)
app.include_router(auth_router)
