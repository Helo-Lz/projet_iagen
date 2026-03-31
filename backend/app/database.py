"""
Database configuration and session management for UsAIn Bot.

Uses SQLAlchemy with SQLite backend. The database file is stored
at data/db.sqlite relative to the project root.
"""

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/db.sqlite")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a database session.

    Ensures the session is properly closed after each request,
    even if an exception occurs.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables defined by ORM models.

    Imports models to ensure they are registered with Base.metadata
    before calling create_all. Also ensures the data/ directory exists.
    """
    # Ensure the data directory exists for SQLite file storage
    db_path = DATABASE_URL.replace("sqlite:///", "")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    # Import all models so Base.metadata knows about them
    from app.models import (  # noqa: F401
        UserProfile,
        TrainingProgram,
        Session,
        SessionFeedback,
        ChatMessage,
    )

    Base.metadata.create_all(bind=engine)
