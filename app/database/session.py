from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.models.db_models import Base


DATABASE_URL = "sqlite:///./hr_ai.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Create all database tables and run lightweight migrations if needed."""

    Base.metadata.create_all(bind=engine)

    # Lightweight migration: ensure job_applications has a candidate_name column so we
    # can store applicant names for shortlisted candidates.
    with engine.begin() as conn:
        result = conn.execute(text("PRAGMA table_info(job_applications)"))
        columns = [row[1] for row in result]
        if "candidate_name" not in columns:
            conn.execute(text("ALTER TABLE job_applications ADD COLUMN candidate_name VARCHAR(255)"))
    
    # Migration: Add SMTP columns to users table
    with engine.begin() as conn:
        result = conn.execute(text("PRAGMA table_info(users)"))
        columns = [row[1] for row in result]
        
        smtp_columns = [
            ("smtp_host", "VARCHAR(255)"),
            ("smtp_port", "INTEGER"),
            ("smtp_username", "VARCHAR(255)"),
            ("smtp_password", "VARCHAR(255)"),
            ("smtp_from_email", "VARCHAR(255)"),
            ("smtp_use_tls", "BOOLEAN"),
        ]
        
        for col_name, col_type in smtp_columns:
            if col_name not in columns:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {col_name} {col_type}"))


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
