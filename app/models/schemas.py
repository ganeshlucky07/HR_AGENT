from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class ResumeScreenResponse(BaseModel):
    job_description: str = Field(..., description="Job description used for screening.")
    skill_match_percent: float = Field(
        ..., description="Percentage of overlapping keywords between resume and job description."
    )
    matched_keywords: List[str] = Field(
        ..., description="Keywords found in both the resume and the job description."
    )
    missing_keywords: List[str] = Field(
        ..., description="Keywords from the job description that were not found in the resume."
    )
    final_score: float = Field(..., description="Overall score (0-100) based on keyword overlap.")


class InterviewBase(BaseModel):
    candidate_name: str = Field(..., description="Full name of the candidate.")
    candidate_email: EmailStr
    role: str = Field(..., description="Job title for the interview.")
    interview_datetime: datetime = Field(
        ..., description="Interview date and time in ISO 8601 format."
    )
    interview_type: str = Field(..., description="Interview type, e.g., online or in-person.")
    location: Optional[str] = Field(
        None, description="Meeting location or online meeting link."
    )
    notes: Optional[str] = Field(None, description="Optional internal notes.")


class InterviewCreate(InterviewBase):
    pass


class InterviewRead(InterviewBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class InterviewWithEmailResponse(InterviewRead):
    email_subject: str
    email_body: str


class OfferLetterRequest(BaseModel):
    candidate_name: str
    role: str
    start_date: date
    salary: str
    manager_name: Optional[str] = None
    company_name: str = "Our Company"


class RejectionEmailRequest(BaseModel):
    candidate_name: str
    role: str
    reason: Optional[str] = None
    company_name: str = "Our Company"


class GeneratedEmailResponse(BaseModel):
    subject: str
    body: str


class HRQuestionRequest(BaseModel):
    question: str = Field(..., description="Natural language HR policy question.")


class HRAnswerResponse(BaseModel):
    answer: str
    sources: List[str]


class SendEmailRequest(BaseModel):
    to_email: EmailStr
    subject: str
    body: str


class SendEmailResponse(BaseModel):
    success: bool
    message: str


class SMTPConfigRequest(BaseModel):
    host: str
    port: int
    username: EmailStr
    password: str
    use_tls: bool = True


class SMTPConfigResponse(BaseModel):
    success: bool
    message: str


class JobPostingBase(BaseModel):
    title: str
    location: Optional[str] = None
    job_type: Optional[str] = None
    description: Optional[str] = None


class JobPostingCreate(JobPostingBase):
    status: str = "open"


class JobPostingUpdate(BaseModel):
    title: Optional[str] = None
    location: Optional[str] = None
    job_type: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


class JobPostingRead(JobPostingBase):
    id: int
    status: str
    created_at: datetime
    updated_at: datetime
    applications_count: int = 0

    class Config:
        from_attributes = True


class JobApplicationRead(BaseModel):
    id: int
    job_posting_id: int
    candidate_email: EmailStr
    resume_filename: str
    created_at: datetime

    class Config:
        from_attributes = True


class CandidateShortlistRead(BaseModel):
    application_id: int
    job_posting_id: int
    job_title: str
    job_description: Optional[str] = None
    candidate_name: Optional[str] = None
    candidate_email: EmailStr
    score: float
    resume_filename: str
    applied_at: datetime


class UserBase(BaseModel):
    email: EmailStr


class UserCreate(UserBase):
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserRead(UserBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    token: str
    new_password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
