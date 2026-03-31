"""Utility functions for running training program generation.

Provides constants, validation, guardrails, date calculations, and
DB persistence.  The ``GenerateProgramTool`` smolagents class has been
removed — orchestration now lives in ``agent.handlers.create_program``.

Designed to work reliably with small models (qwen2.5:1.5b+).
"""

import json
import logging
import re
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Safety guardrails per level — the LLM is free within these bounds
LEVEL_GUARDRAILS = {
    "beginner": {
        "fastest_pace": "5:30",
        "max_weekly_km": 30,
        "max_long_run_km": 10,
        "max_sessions_per_week": 4,
    },
    "intermediate": {
        "fastest_pace": "4:15",
        "max_weekly_km": 55,
        "max_long_run_km": 20,
        "max_sessions_per_week": 5,
    },
    "advanced": {
        "fastest_pace": "3:30",
        "max_weekly_km": 80,
        "max_long_run_km": 30,
        "max_sessions_per_week": 6,
    },
    "expert": {
        "fastest_pace": "3:00",
        "max_weekly_km": 120,
        "max_long_run_km": 38,
        "max_sessions_per_week": 7,
    },
}

# Valid session types (the LLM must pick from these)
VALID_SESSION_TYPES = {"easy_run", "tempo", "interval", "long_run", "recovery"}

# Auto-naming: type -> French name (no creativity needed from LLM)
SESSION_NAMES_FR = {
    "easy_run": "Course facile",
    "tempo": "Tempo",
    "interval": "Fractionné",
    "long_run": "Sortie longue",
    "recovery": "Récupération active",
}

# Auto-descriptions per type
SESSION_DESCRIPTIONS_FR = {
    "easy_run": "Course à allure confortable, respiration facile.",
    "tempo": "Course à allure soutenue, proche du seuil.",
    "interval": "Alternance de phases rapides et de récupération.",
    "long_run": "Sortie longue à allure modérée pour l'endurance.",
    "recovery": "Course très lente pour favoriser la récupération.",
}

# Ideal number of sessions per level
LEVEL_TARGET_SESSIONS = {
    "beginner": 3,
    "intermediate": 4,
    "advanced": 5,
    "expert": 6,
}

# French day name <-> weekday index
DAY_NAMES = {
    0: "lundi",
    1: "mardi",
    2: "mercredi",
    3: "jeudi",
    4: "vendredi",
    5: "samedi",
    6: "dimanche",
}
DAY_INDEX = {v: k for k, v in DAY_NAMES.items()}


# ---------------------------------------------------------------------------
# Pace helpers
# ---------------------------------------------------------------------------


def _pace_to_min(pace_str: str) -> float:
    """Convert '5:30' or '5:30/km' to 5.5 minutes."""
    clean = pace_str.replace("/km", "").strip()
    parts = clean.split(":")
    try:
        return int(parts[0]) + int(parts[1]) / 60
    except (ValueError, IndexError):
        return 6.0  # safe default


def _normalize_pace(pace_str: str) -> str:
    """Normalize pace to 'M:SS/km' format."""
    clean = pace_str.replace("/km", "").strip()
    if not re.match(r"\d{1,2}:\d{2}$", clean):
        return "6:00/km"
    return f"{clean}/km"


def _is_pace_faster(pace_a: str, pace_b: str) -> bool:
    """Return True if pace_a is faster (lower min/km) than pace_b."""
    return _pace_to_min(pace_a) < _pace_to_min(pace_b)


def _parse_days(availability_days: str) -> list[str]:
    """Parse availability days from JSON array or comma-separated string.

    Returns a list of lowercase French day names.
    """
    text = availability_days.strip()
    if text.startswith("["):
        try:
            items = json.loads(text)
            if isinstance(items, list):
                return [
                    str(d).strip().lower()
                    for d in items
                    if str(d).strip().lower() in DAY_INDEX
                ]
        except (json.JSONDecodeError, TypeError):
            pass
    # Comma-separated fallback
    raw = [d.strip().strip("\"'[] ").lower() for d in text.split(",") if d.strip()]
    valid = [d for d in raw if d in DAY_INDEX]
    return valid or ["lundi", "mercredi", "samedi"]


# NOTE: LLM calls and JSON extraction have moved to:
#   - app.agent.llm (call_llm, call_llm_json, extract_json)
#   - app.agent.handlers.create_program (multi-step orchestration)


# ---------------------------------------------------------------------------
# Validation & guardrails
# ---------------------------------------------------------------------------


def _validate_plan(
    plan: dict,
    level: str,
    available_days: list[str],
    n_sessions: int,
) -> dict:
    """Validate and cap the LLM-generated plan within safety guardrails."""
    guardrails = LEVEL_GUARDRAILS.get(level, LEVEL_GUARDRAILS["intermediate"])

    sessions = plan.get("sessions", [])

    # Cap number of sessions
    max_sessions = min(guardrails["max_sessions_per_week"], n_sessions)
    if len(sessions) > max_sessions:
        sessions = sessions[:max_sessions]

    # Validate each session
    weekly_km = 0.0
    used_days = set()
    valid_sessions = []

    for s in sessions:
        # Validate type
        stype = s.get("type", "easy_run")
        if stype not in VALID_SESSION_TYPES:
            stype = "easy_run"
        s["type"] = stype

        # Validate day — must be in available days and not duplicate
        day = str(s.get("day", "")).lower().strip()
        if day not in DAY_INDEX or day not in available_days or day in used_days:
            # Try to assign an unused available day
            remaining = [d for d in available_days if d not in used_days]
            if not remaining:
                continue  # skip this session entirely
            day = remaining[0]
        s["day"] = day
        used_days.add(day)

        # Validate distance (accept "km" or "distance_km" key)
        dist = s.get("km") or s.get("distance_km", 5.0)
        try:
            dist = float(dist)
        except (ValueError, TypeError):
            dist = 5.0
        dist = max(1.0, dist)

        # Cap long run distance
        if stype == "long_run":
            dist = min(dist, guardrails["max_long_run_km"])

        s["km"] = round(dist, 1)
        weekly_km += dist

        # Validate pace (accept with or without /km)
        pace = str(s.get("pace", "6:00")).replace("/km", "").strip()
        if not re.match(r"\d{1,2}:\d{2}$", pace):
            pace = "6:00"
        if _is_pace_faster(pace, guardrails["fastest_pace"]):
            pace = guardrails["fastest_pace"]
        s["pace"] = pace

        valid_sessions.append(s)

    # Cap total weekly volume (reduce proportionally if over)
    max_km = guardrails["max_weekly_km"]
    if weekly_km > max_km and weekly_km > 0:
        ratio = max_km / weekly_km
        for s in valid_sessions:
            s["km"] = round(s["km"] * ratio, 1)

    plan["sessions"] = valid_sessions

    # Validate progression
    progression = str(plan.get("progression", "moderate")).lower().strip()
    if progression not in ("gentle", "moderate", "aggressive"):
        progression = "gentle" if level == "beginner" else "moderate"
    plan["progression"] = progression

    return plan


# ---------------------------------------------------------------------------
# Progression multipliers
# ---------------------------------------------------------------------------


def _progression_to_multipliers(progression: str, total_weeks: int) -> list[int]:
    """Convert a progression label to weekly multipliers with deload weeks."""
    increment = {"gentle": 3, "moderate": 5, "aggressive": 7}.get(progression, 5)

    multipliers = []
    for w in range(total_weeks):
        if w >= total_weeks - 2:
            # Taper: last 2 weeks reduce volume
            multipliers.append(70 if w == total_weeks - 1 else 85)
        elif (w + 1) % 4 == 0:
            # Deload every 4th week
            prev = multipliers[-1] if multipliers else 100
            multipliers.append(max(80, prev - 15))
        else:
            base = 100 + (w * increment)
            multipliers.append(min(base, 145))
    return multipliers


# ---------------------------------------------------------------------------
# Deterministic fallback (used when LLM fails)
# ---------------------------------------------------------------------------


def _fallback_plan(
    level: str,
    goal: str,
    available_days: list[str],
    n_sessions: int,
) -> dict:
    """Generate a basic deterministic plan when the LLM fails."""
    days = available_days[:n_sessions]
    if not days:
        days = ["lundi", "mercredi", "samedi"][:n_sessions]

    base_dist = {"beginner": 4, "intermediate": 6, "advanced": 8, "expert": 10}
    base_pace = {
        "beginner": "6:45",
        "intermediate": "5:45",
        "advanced": "5:00",
        "expert": "4:30",
    }
    long_pace = {
        "beginner": "7:15",
        "intermediate": "6:15",
        "advanced": "5:30",
        "expert": "5:00",
    }

    # Sort days to put weekend last (for long run)
    weekend = {"samedi", "dimanche"}
    weekdays = [d for d in days if d not in weekend]
    weekends = [d for d in days if d in weekend]
    sorted_days = weekdays + weekends

    sessions = []
    for i, day in enumerate(sorted_days):
        if i == len(sorted_days) - 1:
            # Last session = long run
            sessions.append(
                {
                    "day": day,
                    "type": "long_run",
                    "km": round(base_dist.get(level, 5) * 1.5, 1),
                    "pace": long_pace.get(level, "6:30"),
                }
            )
        elif i == 0:
            sessions.append(
                {
                    "day": day,
                    "type": "easy_run",
                    "km": base_dist.get(level, 5),
                    "pace": base_pace.get(level, "6:00"),
                }
            )
        else:
            sessions.append(
                {
                    "day": day,
                    "type": "tempo",
                    "km": round(base_dist.get(level, 5) * 0.8, 1),
                    "pace": base_pace.get(level, "6:00"),
                }
            )

    progression = "gentle" if level == "beginner" else "moderate"
    return {"sessions": sessions, "progression": progression}


# ---------------------------------------------------------------------------
# Build full multi-week program from LLM weekly template
# ---------------------------------------------------------------------------


def build_program_from_plan(
    plan: dict,
    level: str,
    goal: str,
    target_date: str,
    total_weeks: int,
    weather_summary: str,
) -> dict:
    """Expand the LLM's weekly template into a full multi-week program.

    Supports two modes for weekly volume progression:
    - **LLM-driven** (preferred): ``plan["weekly_plan"]`` contains a list
      of ``{"week": N, "theme": "...", "volume_pct": X}`` dicts produced
      by the LLM.  Each week's volume_pct is used directly.
    - **Fallback**: if ``weekly_plan`` is absent, falls back to the old
      ``_progression_to_multipliers()`` based on a progression label.
    """
    target_dt = datetime.strptime(target_date, "%Y-%m-%d")
    today = datetime.now()
    start_dt = today + timedelta(days=(7 - today.weekday()) % 7 or 7)  # Next Monday

    template_sessions = plan.get("sessions", [])

    # Prefer LLM-driven weekly plan, fallback to label-based multipliers
    weekly_plan = plan.get("weekly_plan")
    if weekly_plan and len(weekly_plan) >= total_weeks:
        multipliers = [w.get("volume_pct", 100) for w in weekly_plan[:total_weeks]]
        # Store progression label from dominant theme
        progression = "moderate"
    else:
        progression = plan.get("progression", "moderate")
        multipliers = _progression_to_multipliers(progression, total_weeks)

    all_sessions = []
    for week_num in range(1, total_weeks + 1):
        week_start = start_dt + timedelta(weeks=week_num - 1)
        multiplier = (
            multipliers[week_num - 1] if week_num - 1 < len(multipliers) else 100
        )
        factor = multiplier / 100.0

        for tmpl in template_sessions:
            day_name = tmpl["day"]
            day_idx = DAY_INDEX.get(day_name, 0)

            session_date = week_start + timedelta(
                days=(day_idx - week_start.weekday()) % 7
            )
            if session_date > target_dt:
                continue

            stype = tmpl.get("type", "easy_run")
            dist = round(tmpl["km"] * factor, 1)
            guardrails = LEVEL_GUARDRAILS.get(level, LEVEL_GUARDRAILS["intermediate"])
            if stype == "long_run":
                dist = min(dist, guardrails["max_long_run_km"])

            pace = tmpl.get("pace", "6:00")
            duration = round(dist * _pace_to_min(pace))

            all_sessions.append(
                {
                    "week": week_num,
                    "multiplier_pct": multiplier,
                    "day_of_week": day_name,
                    "date": session_date.strftime("%Y-%m-%d"),
                    "session_type": stype,
                    "name": SESSION_NAMES_FR.get(stype, "Séance"),
                    "distance_km": dist,
                    "duration_min": duration,
                    "target_pace": _normalize_pace(pace),
                    "description": SESSION_DESCRIPTIONS_FR.get(stype, ""),
                }
            )

    goal_distances = {
        "5km": 5,
        "10km": 10,
        "semi-marathon": 21.1,
        "semi": 21.1,
        "marathon": 42.195,
    }

    # Compute rest days from template
    session_days = {s["day"] for s in template_sessions}
    rest_days = [d for d in DAY_INDEX if d not in session_days]

    program = {
        "program_name": f"Préparation {goal}",
        "goal": goal,
        "goal_distance_km": goal_distances.get(goal.lower().replace(" ", "-"), 10),
        "level": level,
        "target_date": target_date,
        "total_weeks": total_weeks,
        "sessions_per_week": len(template_sessions),
        "total_sessions": len(all_sessions),
        "progression": progression,
        "weekly_plan": weekly_plan or [],
        "rest_days": rest_days,
        "weather_summary": weather_summary,
        "sessions": all_sessions,
    }
    return program


# ---------------------------------------------------------------------------
# DB persistence
# ---------------------------------------------------------------------------


def _save_program_to_db(user_id: int, program: dict) -> int | None:
    """Persist the generated program and its sessions to the database."""
    try:
        from app.database import SessionLocal
        from app.models import TrainingProgram, Session as SessionModel

        db = SessionLocal()
        try:
            # Deactivate any existing active program for this user
            db.query(TrainingProgram).filter(
                TrainingProgram.user_id == user_id,
                TrainingProgram.status == "active",
            ).update({"status": "paused"})

            target_dt = None
            if program.get("target_date"):
                try:
                    target_dt = datetime.strptime(program["target_date"], "%Y-%m-%d")
                except (ValueError, TypeError):
                    pass

            db_program = TrainingProgram(
                user_id=user_id,
                name=program.get("program_name", "Programme d'entraînement"),
                description=program.get("progression", ""),
                goal=program.get("goal", ""),
                target_date=target_dt,
                status="active",
            )
            db.add(db_program)
            db.flush()

            for idx, s in enumerate(program.get("sessions", [])):
                session_date = datetime.now() + timedelta(days=idx)
                if s.get("date"):
                    try:
                        session_date = datetime.strptime(s["date"], "%Y-%m-%d")
                    except (ValueError, TypeError):
                        pass

                db_session = SessionModel(
                    program_id=db_program.id,
                    date=session_date,
                    session_type=s.get("session_type", "easy_run"),
                    distance_km=float(s.get("distance_km", 0)),
                    duration_min=s.get("duration_min"),
                    target_pace=s.get("target_pace", ""),
                    description=s.get("description", ""),
                    status="planned",
                    order_index=idx,
                )
                db.add(db_session)

            db.commit()
            logger.info(
                "Program %d saved for user %d with %d sessions",
                db_program.id,
                user_id,
                len(program.get("sessions", [])),
            )
            return db_program.id
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
    except Exception as e:
        logger.error("Failed to save program to DB: %s", e)
        return None


# ---------------------------------------------------------------------------
# Markdown summary
# ---------------------------------------------------------------------------


def _format_program_summary(program: dict, program_id: int | None) -> str:
    """Build a concise markdown summary of the generated program."""
    total_weeks = program.get("total_weeks", 0)
    sessions_per_week = program.get("sessions_per_week", 0)
    total_sessions = program.get("total_sessions", 0)
    goal = program.get("goal", "")
    level = program.get("level", "")
    target_date = program.get("target_date", "")
    progression = program.get("progression", "")
    rest_days = program.get("rest_days", [])

    sessions = program.get("sessions", [])
    week1 = [s for s in sessions if s.get("week") == 1]

    lines = [
        f"## Programme créé : Préparation {goal}",
        "",
        f"**{total_weeks} semaines** | **{sessions_per_week} séances/semaine** "
        f"| **{total_sessions} séances au total** | Niveau : **{level}**",
        f"Date de la course : **{target_date}**",
        f"Progression : **{progression}**",
        "",
    ]

    # Rest days
    if rest_days:
        rest_str = ", ".join(d.capitalize() for d in rest_days)
        lines.append(f"Jours de repos : {rest_str}")
        lines.append("")

    # Weather
    weather = program.get("weather_summary")
    if weather:
        lines.append(f"> {weather.splitlines()[0]}")
        lines.append("")

    # Week 1 table
    if week1:
        lines.append("### Semaine 1")
        lines.append("")
        lines.append("| Jour | Séance | Distance | Allure | Durée |")
        lines.append("|------|--------|----------|--------|-------|")
        for s in week1:
            day = s.get("day_of_week", "").capitalize()
            name = s.get("name", "Séance")
            dist = s.get("distance_km", 0)
            pace = s.get("target_pace", "")
            dur = s.get("duration_min", "")
            lines.append(f"| {day} | {name} | {dist} km | {pace} | {dur} min |")

    lines.append("")
    if program_id:
        lines.append("Programme sauvegardé avec succès !")
        lines.append("")
        lines.append(f"[PROGRAM_ID:{program_id}]")
    else:
        lines.append("Erreur : le programme n'a pas pu être sauvegardé en base.")

    return "\n".join(lines)
