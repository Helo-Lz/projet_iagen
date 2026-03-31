"""
Pydantic v2 schemas for UsAIn Bot API request/response validation.

Organized by domain entity: UserProfile, TrainingProgram, Session,
SessionFeedback, ChatMessage, plus specialized request/response models
for AI-driven program generation and adjustment.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# UserProfile
# ---------------------------------------------------------------------------


class UserProfileCreate(BaseModel):
    """Schema for creating a new runner profile."""

    name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=10, le=120)
    weight_kg: float = Field(..., gt=0)
    level: str = Field(
        ...,
        pattern=r"^(beginner|intermediate|advanced|expert)$",
        description="Runner level",
    )
    goal: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Target race, e.g. 10km, semi-marathon, marathon",
    )
    target_date: Optional[datetime] = None
    availability_days: list[str] = Field(
        ...,
        min_length=1,
        description="List of available weekday names, e.g. ['monday', 'wednesday']",
    )
    injuries: Optional[str] = None
    location_city: Optional[str] = Field(None, max_length=100)


class UserProfileUpdate(BaseModel):
    """Schema for partial updates to an existing runner profile."""

    name: Optional[str] = Field(None, min_length=1, max_length=100)
    age: Optional[int] = Field(None, ge=10, le=120)
    weight_kg: Optional[float] = Field(None, gt=0)
    level: Optional[str] = Field(
        None,
        pattern=r"^(beginner|intermediate|advanced|expert)$",
    )
    goal: Optional[str] = Field(None, min_length=1, max_length=50)
    target_date: Optional[datetime] = None
    availability_days: Optional[list[str]] = None
    injuries: Optional[str] = None
    location_city: Optional[str] = Field(None, max_length=100)


class UserProfileResponse(BaseModel):
    """Schema returned when reading a runner profile."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    age: int
    weight_kg: float
    level: str
    goal: str
    target_date: Optional[datetime] = None
    availability_days: str  # JSON string as stored in DB
    injuries: Optional[str] = None
    location_city: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# TrainingProgram
# ---------------------------------------------------------------------------


class TrainingProgramCreate(BaseModel):
    """Schema for manually creating a training program."""

    user_id: int
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    goal: str = Field(..., min_length=1, max_length=50)
    target_date: Optional[datetime] = None
    status: str = Field(
        default="active",
        pattern=r"^(active|completed|paused)$",
    )


class TrainingProgramResponse(BaseModel):
    """Schema returned when reading a training program."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    description: Optional[str] = None
    goal: str
    target_date: Optional[datetime] = None
    status: str
    created_at: datetime
    updated_at: datetime
    sessions: list["SessionResponse"] = []


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------


class SessionCreate(BaseModel):
    """Schema for creating an individual training session."""

    program_id: int
    date: datetime
    session_type: str = Field(
        ...,
        pattern=r"^(easy_run|tempo|interval|long_run|recovery|rest)$",
        description="Type of training session",
    )
    distance_km: float = Field(..., ge=0)
    duration_min: Optional[int] = Field(None, ge=0)
    target_pace: Optional[str] = Field(
        None,
        max_length=20,
        description="Target pace, e.g. 5:30/km",
    )
    description: Optional[str] = None
    status: str = Field(
        default="planned",
        pattern=r"^(planned|completed|skipped)$",
    )
    order_index: int = Field(default=0, ge=0)


class SessionUpdate(BaseModel):
    """Schema for partial updates to an existing session."""

    date: Optional[datetime] = None
    session_type: Optional[str] = Field(
        None,
        pattern=r"^(easy_run|tempo|interval|long_run|recovery|rest)$",
    )
    distance_km: Optional[float] = Field(None, ge=0)
    duration_min: Optional[int] = Field(None, ge=0)
    target_pace: Optional[str] = Field(None, max_length=20)
    description: Optional[str] = None
    status: Optional[str] = Field(
        None,
        pattern=r"^(planned|completed|skipped)$",
    )
    order_index: Optional[int] = Field(None, ge=0)


class SessionResponse(BaseModel):
    """Schema returned when reading a training session."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    program_id: int
    date: datetime
    session_type: str
    distance_km: float
    duration_min: Optional[int] = None
    target_pace: Optional[str] = None
    description: Optional[str] = None
    status: str
    order_index: int
    created_at: datetime
    updated_at: datetime
    feedback: Optional["SessionFeedbackResponse"] = None


# ---------------------------------------------------------------------------
# SessionFeedback
# ---------------------------------------------------------------------------


class SessionFeedbackCreate(BaseModel):
    """Schema for submitting feedback after completing a session."""

    actual_duration_min: Optional[int] = Field(None, ge=0)
    actual_pace: Optional[str] = Field(None, max_length=20)
    feeling: int = Field(
        ...,
        ge=1,
        le=10,
        description="Subjective feeling from 1 (terrible) to 10 (amazing)",
    )
    comment: Optional[str] = None


class SessionFeedbackResponse(BaseModel):
    """Schema returned when reading session feedback."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    actual_duration_min: Optional[int] = None
    actual_pace: Optional[str] = None
    feeling: int
    comment: Optional[str] = None
    ai_recommendation: Optional[str] = None
    program_adjusted: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# ChatMessage
# ---------------------------------------------------------------------------


class ChatMessageCreate(BaseModel):
    """Schema for sending a chat message to the AI coach."""

    user_id: Optional[int] = None
    role: str = Field(
        ...,
        pattern=r"^(user|assistant|system)$",
    )
    content: str = Field(..., min_length=1)


class ChatMessageResponse(BaseModel):
    """Schema returned when reading a chat message."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[int] = None
    role: str
    content: str
    created_at: datetime


# ---------------------------------------------------------------------------
# AI-specific request/response models
# ---------------------------------------------------------------------------


class ProgramGenerateRequest(BaseModel):
    """Request body for AI-driven training program generation.

    Contains all the information the AI coach needs to build
    a personalized multi-week training plan.
    """

    level: str = Field(
        ...,
        pattern=r"^(beginner|intermediate|advanced|expert)$",
    )
    goal: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Target race, e.g. 10km, semi-marathon, marathon",
    )
    target_date: Optional[datetime] = None
    availability_days: list[str] = Field(
        ...,
        min_length=1,
        description="List of available weekday names",
    )
    injuries: Optional[str] = None
    location_city: Optional[str] = Field(None, max_length=100)


class ProgramAdjustResponse(BaseModel):
    """Response returned after the AI adjusts a program based on feedback."""

    sessions_modified: list[SessionResponse] = Field(
        ...,
        description="List of sessions that were modified by the AI",
    )
    recommendation: str = Field(
        ...,
        description="AI coach recommendation explaining the adjustments",
    )


# Rebuild models to resolve forward references
TrainingProgramResponse.model_rebuild()
SessionResponse.model_rebuild()
