"""Program modification handler.

Handles requests to modify, adjust, or adapt an existing training
program.  Reads the current program + weather + conversation from DB,
then uses 2 LLM calls to understand the request and generate a response.

LLM calls: 2
  1. Understand what modification is needed and compute adjustments
  2. Generate a natural-language response presenting the changes
"""

import json
import logging
from datetime import datetime

from app.agent.llm import call_llm, call_llm_json
from app.agent.tools.weather import fetch_forecast
from app.database import SessionLocal
from app.models import (
    TrainingProgram,
    Session as SessionModel,
    UserProfile,
)

logger = logging.getLogger(__name__)


def handle_modify_program(
    user_id: int,
    user_message: str,
    history: list[dict],
    trace_id: str | None = None,
) -> str:
    """Modify the user's active training program based on their request.

    Parameters
    ----------
    user_id : int
        The athlete's user profile ID.
    user_message : str
        The user's message describing the desired modification.
    history : list[dict]
        Recent conversation history.

    Returns
    -------
    str
        Markdown-formatted response describing the changes made.
    """
    db = SessionLocal()
    try:
        # Load profile
        profile = db.query(UserProfile).filter(UserProfile.id == user_id).first()
        if not profile:
            return "Erreur : profil non trouvé."

        # Load active program
        program = (
            db.query(TrainingProgram)
            .filter(
                TrainingProgram.user_id == user_id,
                TrainingProgram.status == "active",
            )
            .first()
        )
        if not program:
            return (
                "Tu n'as pas de programme actif pour le moment. "
                "Demande-moi d'en créer un si tu veux !"
            )

        # Load upcoming sessions (planned, in the future)
        now = datetime.now()
        upcoming = (
            db.query(SessionModel)
            .filter(
                SessionModel.program_id == program.id,
                SessionModel.date >= now,
                SessionModel.status == "planned",
            )
            .order_by(SessionModel.date)
            .limit(10)
            .all()
        )

        if not upcoming:
            return (
                "Toutes tes séances sont déjà passées ou complétées. "
                "Veux-tu que je crée un nouveau programme ?"
            )

        # Build session summary for LLM
        sessions_info = []
        for s in upcoming:
            sessions_info.append(
                {
                    "id": s.id,
                    "date": s.date.strftime("%Y-%m-%d"),
                    "day": s.date.strftime("%A"),
                    "type": s.session_type,
                    "distance_km": s.distance_km,
                    "duration_min": s.duration_min,
                    "pace": s.target_pace or "",
                }
            )

        sessions_json = json.dumps(sessions_info, ensure_ascii=False)

        # Fetch weather if city available
        weather_block = ""
        city = profile.location_city or ""
        if city:
            forecast = fetch_forecast(city, days=7)
            if forecast:
                lines = []
                for day in forecast:
                    lines.append(
                        f"  {day['day'].capitalize()} {day['date']}: "
                        f"{day['weather']}, {day['temp_min']}-{day['temp_max']}°C"
                    )
                weather_block = "\nMétéo:\n" + "\n".join(lines) + "\n"

        # ==============================================================
        # LLM CALL 1: Understand the modification and compute changes
        # ==============================================================
        step1_prompt = f"""\
L'athlète demande de modifier son programme d'entraînement.
Son message: "{user_message}"

Programme actif: {program.name} (objectif: {program.goal})
Niveau: {profile.level}
Blessures: {profile.injuries or "aucune"}
{weather_block}
Prochaines séances:
{sessions_json}

Analyse la demande et propose des modifications concrètes.
Pour chaque séance à modifier, indique l'id et les nouveaux champs.
Tu peux modifier: date (format YYYY-MM-DD), session_type, distance_km, duration_min, target_pace.
Pour DÉPLACER une séance, change sa "date" vers la nouvelle date.

JSON: {{"analysis": "explication courte", "modifications": [{{"id": 123, "date": "2026-04-15", "distance_km": 5.0, "session_type": "easy_run", "target_pace": "6:00/km", "reason": "déplacé au mardi pour éviter la pluie"}}], "no_change_ids": [456, 789]}}"""

        step1 = call_llm_json(
            [{"role": "user", "content": step1_prompt}],
            temperature=0.2,
            num_ctx=4096,
            metadata={
                "trace_id": trace_id,
                "trace_name": "modify_program",
                "generation_name": "modify_understand",
                "tags": ["modify_program", "step-1"],
            }
            if trace_id
            else None,
        )

        # Apply modifications to DB
        changes_applied = []
        analysis = "Modification du programme"

        if step1:
            analysis = step1.get("analysis", analysis)
            modifications = step1.get("modifications", [])

            for mod in modifications:
                session_id = mod.get("id")
                if not session_id:
                    continue

                session = (
                    db.query(SessionModel).filter(SessionModel.id == session_id).first()
                )
                if not session or session.program_id != program.id:
                    continue

                # Apply changes
                changed_fields = []
                if "date" in mod and mod["date"]:
                    try:
                        new_date = datetime.strptime(str(mod["date"]), "%Y-%m-%d")
                        old_date_str = session.date.strftime("%A %d/%m")
                        session.date = new_date
                        new_date_str = new_date.strftime("%A %d/%m")
                        changed_fields.append(
                            f"déplacé: {old_date_str} → {new_date_str}"
                        )
                    except (ValueError, TypeError):
                        logger.warning("Invalid date in modification: %s", mod["date"])
                if "distance_km" in mod:
                    old_val = session.distance_km
                    session.distance_km = float(mod["distance_km"])
                    changed_fields.append(
                        f"distance: {old_val} → {session.distance_km} km"
                    )
                if "duration_min" in mod and mod["duration_min"]:
                    old_val = session.duration_min
                    session.duration_min = int(mod["duration_min"])
                    changed_fields.append(
                        f"durée: {old_val} → {session.duration_min} min"
                    )
                if "session_type" in mod:
                    old_val = session.session_type
                    session.session_type = mod["session_type"]
                    changed_fields.append(f"type: {old_val} → {session.session_type}")
                if "target_pace" in mod and mod["target_pace"]:
                    old_val = session.target_pace
                    session.target_pace = str(mod["target_pace"])
                    changed_fields.append(f"allure: {old_val} → {session.target_pace}")

                if changed_fields:
                    changes_applied.append(
                        {
                            "date": session.date.strftime("%Y-%m-%d"),
                            "changes": changed_fields,
                            "reason": mod.get("reason", ""),
                        }
                    )

            if changes_applied:
                db.commit()
                logger.info(
                    "Modified %d sessions for program %d",
                    len(changes_applied),
                    program.id,
                )
        else:
            logger.warning("Step 1 (modification analysis) returned no valid JSON")

        # ==============================================================
        # LLM CALL 2: Generate natural-language response
        # ==============================================================
        changes_summary = ""
        if changes_applied:
            lines = []
            for c in changes_applied:
                changes_str = ", ".join(c["changes"])
                lines.append(f"- {c['date']}: {changes_str}")
                if c["reason"]:
                    lines.append(f"  Raison: {c['reason']}")
            changes_summary = "\n".join(lines)
        else:
            changes_summary = "Aucune modification concrète n'a été appliquée."

        step2_prompt = f"""\
Tu as analysé et modifié le programme d'entraînement d'un coureur.

Demande de l'athlète: "{user_message}"
Analyse: {analysis}

Modifications appliquées:
{changes_summary}

Présente les changements de façon claire, motivante et concise en français.
Utilise le Markdown. Explique pourquoi ces changements sont bons pour l'athlète."""

        try:
            response = call_llm(
                [{"role": "user", "content": step2_prompt}],
                system=(
                    "Tu es UsAIn Bot, un coach de course à pied bienveillant. "
                    "Tu présentes les modifications de programme avec clarté en français."
                ),
                temperature=0.7,
                num_ctx=4096,
                metadata={
                    "trace_id": trace_id,
                    "trace_name": "modify_program",
                    "generation_name": "modify_response",
                    "tags": ["modify_program", "step-2"],
                }
                if trace_id
                else None,
            )
            return response
        except Exception as e:
            logger.error("Step 2 (presentation) failed: %s", e)
            # Fallback: return raw changes
            if changes_applied:
                return f"**Modifications appliquées:**\n\n{changes_summary}"
            return "Je n'ai pas pu modifier le programme. Peux-tu préciser ta demande ?"

    except Exception as e:
        logger.error("modify_program handler failed: %s", e)
        return "Désolé, une erreur est survenue lors de la modification du programme."
    finally:
        db.close()
