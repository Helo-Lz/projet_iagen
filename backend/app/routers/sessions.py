"""
Session CRUD and feedback endpoints with AI-driven program adjustment.

Provides listing, retrieval, update of individual training sessions
and a feedback endpoint that leverages the LLM to recommend
adjustments to the remaining program.
"""

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DBSession

from app.agent.llm import call_llm
from app.agent.tools.generate_program import SESSION_NAMES_FR
from app.database import get_db
from app.models import Session as SessionModel, SessionFeedback, TrainingProgram
from app.schemas import (
    SessionFeedbackCreate,
    SessionFeedbackResponse,
    SessionResponse,
    SessionUpdate,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/sessions/{program_id}", response_model=list[SessionResponse])
def list_sessions(program_id: int, db: DBSession = Depends(get_db)):
    """List all sessions for a given training program, ordered by index."""
    return (
        db.query(SessionModel)
        .filter(SessionModel.program_id == program_id)
        .order_by(SessionModel.order_index)
        .all()
    )


@router.get("/session/{session_id}", response_model=SessionResponse)
def get_session(session_id: int, db: DBSession = Depends(get_db)):
    """Retrieve a single training session by ID."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.put("/session/{session_id}", response_model=SessionResponse)
def update_session(
    session_id: int,
    update: SessionUpdate,
    db: DBSession = Depends(get_db),
):
    """Partially update an existing training session."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    for key, value in update.model_dump(exclude_unset=True).items():
        setattr(session, key, value)
    db.commit()
    db.refresh(session)
    return session


@router.post("/session/{session_id}/feedback", response_model=SessionFeedbackResponse)
def submit_feedback(
    session_id: int,
    feedback: SessionFeedbackCreate,
    db: DBSession = Depends(get_db),
):
    """Submit post-session feedback and get AI recommendation for program adjustment."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Prevent duplicate feedback
    existing = (
        db.query(SessionFeedback)
        .filter(SessionFeedback.session_id == session_id)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=400, detail="Feedback already submitted for this session"
        )

    # Mark session as completed
    session.status = "completed"

    # Gather remaining planned sessions for AI context
    remaining = (
        db.query(SessionModel)
        .filter(
            SessionModel.program_id == session.program_id,
            SessionModel.status == "planned",
            SessionModel.order_index > session.order_index,
        )
        .order_by(SessionModel.order_index)
        .all()
    )

    # Ask AI for adjustment recommendation
    ai_recommendation = _get_ai_recommendation(session, feedback, remaining)

    # Persist feedback
    db_feedback = SessionFeedback(
        session_id=session_id,
        actual_duration_min=feedback.actual_duration_min,
        actual_pace=feedback.actual_pace,
        feeling=feedback.feeling,
        comment=feedback.comment,
        ai_recommendation=ai_recommendation,
        program_adjusted=bool(ai_recommendation),
    )
    db.add(db_feedback)
    db.commit()
    db.refresh(db_feedback)
    return db_feedback


@router.get("/sessions/all/{user_id}", response_model=list[SessionResponse])
def list_all_user_sessions(user_id: int, db: DBSession = Depends(get_db)):
    """Get all sessions for a user across all programs (calendar view)."""
    return (
        db.query(SessionModel)
        .join(TrainingProgram)
        .filter(TrainingProgram.user_id == user_id)
        .order_by(SessionModel.date)
        .all()
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_ai_recommendation(
    session: SessionModel,
    feedback: SessionFeedbackCreate,
    remaining: list[SessionModel],
) -> str:
    """Call the LLM to analyse feedback and suggest program adjustments.

    Uses a single focused LLM call instead of the old agent.run() approach.
    """
    try:
        session_name = SESSION_NAMES_FR.get(session.session_type, session.session_type)
        session_info = (
            f"Séance: {session_name}, {session.distance_km} km @ {session.target_pace}"
        )

        feedback_info = (
            f"Ressenti: {feedback.feeling}/10, "
            f"allure réelle: {feedback.actual_pace or 'non renseignée'}, "
            f"durée réelle: {feedback.actual_duration_min or '?'} min, "
            f"commentaire: {feedback.comment or 'aucun'}"
        )

        remaining_info = (
            "\n".join(
                f"- {s.date.strftime('%Y-%m-%d')}: "
                f"{SESSION_NAMES_FR.get(s.session_type, s.session_type)}, "
                f"{s.distance_km} km @ {s.target_pace}"
                for s in remaining[:5]
            )
            or "Aucune séance restante"
        )

        prompt = f"""\
Analyse le feedback d'un coureur après sa séance et donne une recommandation.

{session_info}
{feedback_info}

Prochaines séances planifiées:
{remaining_info}

Donne une recommandation courte et concrète (2-3 phrases):
- Faut-il ajuster les prochaines séances ? Si oui, lesquelles et comment ?
- Conseils de récupération si nécessaire.
- Utilise les noms français des séances (Course facile, Sortie longue, Tempo, etc.), JAMAIS les identifiants techniques.
- Tutoie l'athlète."""

        trace_id = str(uuid.uuid4())
        result = call_llm(
            [{"role": "user", "content": prompt}],
            system=(
                "Tu es un coach de course à pied expert. "
                "Analyse le feedback et donne une recommandation concise en français."
            ),
            temperature=0.5,
            num_ctx=2048,
            metadata={
                "trace_id": trace_id,
                "trace_name": "feedback_recommendation",
                "generation_name": "feedback_recommendation",
                "tags": ["feedback"],
            },
        )
        return result

    except Exception as e:
        logger.error("AI recommendation error: %s", e)
        return "Impossible d'obtenir une recommandation IA pour le moment."
