from datetime import date, datetime
from typing import Optional, Tuple


def _format_datetime(dt: datetime) -> str:
    return dt.strftime("%A, %d %B %Y at %I:%M %p")


def generate_interview_email(
    candidate_name: str,
    role: str,
    interview_datetime: datetime,
    interview_type: str,
    location: Optional[str] = None,
) -> Tuple[str, str]:
    """Generate a simple, readable interview invitation email."""
    when = _format_datetime(interview_datetime)
    location_text = location or "We will share the meeting details separately."

    subject = f"Interview for {role} - {when}"
    body = (
        f"Dear {candidate_name},\n\n"
        f"Thank you for your interest in the {role} position.\n\n"
        f"We would like to invite you to a {interview_type.lower()} interview scheduled on {when}.\n"
        f"Location / Meeting link: {location_text}\n\n"
        "Please reply to confirm your availability or propose an alternative time.\n\n"
        "Best regards,\n"
        "HR Team"
    )
    return subject, body


def generate_offer_letter_email(
    candidate_name: str,
    role: str,
    start_date: date,
    salary: str,
    manager_name: Optional[str] = None,
    company_name: str = "Our Company",
) -> Tuple[str, str]:
    """Generate a simple offer letter style email body."""
    subject = f"Offer for {role} position at {company_name}"
    reporting_line = f"You will report to {manager_name}." if manager_name else ""
    start = start_date.strftime("%A, %d %B %Y")

    body = (
        f"Dear {candidate_name},\n\n"
        f"We are pleased to offer you the position of {role} at {company_name}.\n\n"
        f"Your expected start date is {start} and your compensation will be {salary}.\n"
        f"{reporting_line}\n\n"
        "This offer is contingent on successful completion of any remaining background "
        "checks and documentation.\n\n"
        "Please review the terms and let us know if you have any questions.\n\n"
        "Best regards,\n"
        "HR Team"
    )
    return subject, body


def generate_rejection_email(
    candidate_name: str,
    role: str,
    reason: Optional[str] = None,
    company_name: str = "Our Company",
) -> Tuple[str, str]:
    """Generate a polite rejection email."""
    subject = f"Application update for {role} at {company_name}"

    default_reason = (
        "After careful consideration, we will not be moving forward with your "
        "application at this time."
    )
    reason_text = (
        f"After careful consideration, {reason.strip()}"
        if reason and reason.strip()
        else default_reason
    )

    body = (
        f"Dear {candidate_name},\n\n"
        f"Thank you for taking the time to apply for the {role} role at {company_name}.\n\n"
        f"{reason_text}\n\n"
        "We truly appreciate your interest and encourage you to apply for future "
        "opportunities that match your profile.\n\n"
        "We wish you all the best in your job search.\n\n"
        "Best regards,\n"
        "HR Team"
    )
    return subject, body
