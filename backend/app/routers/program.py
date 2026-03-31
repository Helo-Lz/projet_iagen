"""
Program generation and management endpoints.

Uses the multi-step LLM pipeline to generate personalized training programs
and provides retrieval endpoints for programs by user or ID.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DBSession

from app.agent.handlers.create_program import handle_create_program
from app.database import get_db
from app.models import (
    Session as SessionModel,
    SessionFeedback,
    TrainingProgram,
    UserProfile,
)
from app.schemas import ProgramGenerateRequest, TrainingProgramResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/program/generate/{user_id}")
def generate_program(
    user_id: int,
    request: ProgramGenerateRequest,
    db: DBSession = Depends(get_db),
):
    """Use the multi-step LLM pipeline to generate a training program.

    Delegates to handle_create_program which reads the profile from DB,
    runs 4 LLM calls, validates, and saves the program.
    Returns the freshly created TrainingProgram model.
    """
    # Verify user profile exists
    profile = db.query(UserProfile).filter(UserProfile.id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="User profile not found")

    try:
        result = handle_create_program(user_id)
        logger.info("Program generation result: %s...", result[:200])
    except Exception as e:
        logger.error("Program generation error: %s", e)
        raise HTTPException(status_code=500, detail=f"Program generation error: {e}")

    # Retrieve the freshly created active program to return as response
    program = (
        db.query(TrainingProgram)
        .filter(
            TrainingProgram.user_id == user_id,
            TrainingProgram.status == "active",
        )
        .first()
    )
    if not program:
        raise HTTPException(
            status_code=500,
            detail="Program was generated but could not be retrieved",
        )

    db.refresh(program)
    return program


@router.get("/program/active/{user_id}", response_model=TrainingProgramResponse)
def get_active_program(user_id: int, db: DBSession = Depends(get_db)):
    """Get the currently active training program for a user."""
    program = (
        db.query(TrainingProgram)
        .filter(TrainingProgram.user_id == user_id, TrainingProgram.status == "active")
        .first()
    )
    if not program:
        raise HTTPException(status_code=404, detail="No active program found")
    return program


@router.get("/program/{program_id}", response_model=TrainingProgramResponse)
def get_program(program_id: int, db: DBSession = Depends(get_db)):
    """Retrieve a training program by its ID."""
    program = db.query(TrainingProgram).filter(TrainingProgram.id == program_id).first()
    if not program:
        raise HTTPException(status_code=404, detail="Program not found")
    return program


@router.get("/programs/{user_id}", response_model=list[TrainingProgramResponse])
def list_programs(user_id: int, db: DBSession = Depends(get_db)):
    """List all training programs for a given user."""
    return db.query(TrainingProgram).filter(TrainingProgram.user_id == user_id).all()


@router.delete("/program/active/{user_id}")
def delete_active_program(user_id: int, db: DBSession = Depends(get_db)):
    """Delete the active training program and all its sessions/feedback."""
    programs = (
        db.query(TrainingProgram)
        .filter(TrainingProgram.user_id == user_id, TrainingProgram.status == "active")
        .all()
    )
    if not programs:
        raise HTTPException(status_code=404, detail="No active program found")

    for program in programs:
        session_ids = [
            s.id
            for s in db.query(SessionModel)
            .filter(SessionModel.program_id == program.id)
            .all()
        ]
        if session_ids:
            db.query(SessionFeedback).filter(
                SessionFeedback.session_id.in_(session_ids)
            ).delete(synchronize_session=False)
            db.query(SessionModel).filter(SessionModel.program_id == program.id).delete(
                synchronize_session=False
            )
        db.delete(program)

    db.commit()
    return {"detail": f"Deleted {len(programs)} active program(s)"}
