"""Multi-step program creation handler.

Orchestrates 4 focused LLM calls to generate a personalized training
program, then validates with Python guardrails and saves to DB.

LLM calls: 4  (+ 1 for the router = 5 total)
  1. Choose training days (number + which days — LLM decides freely)
  2. Define sessions for each day (types, distances, paces, weather-aware)
  3. Plan weekly loads (theme + volume % for EVERY week)
  4. Write a natural coach presentation for the athlete

Python steps between LLM calls:
  - Minimal validation (valid types, positive distances, pace format)
  - Build full multi-week program from template + per-week loads
  - Save to database

Design principle: the LLM makes ALL creative coaching decisions.
Python only handles data integrity and persistence.
"""

import logging
from datetime import datetime, timedelta

from app.agent.llm import call_llm, call_llm_json
from app.agent.tools.generate_program import (
    DAY_INDEX,
    VALID_SESSION_TYPES,
    SESSION_NAMES_FR,
    _parse_days,
    _validate_plan,
    build_program_from_plan,
    _save_program_to_db,
    _format_program_summary,
)
from app.agent.tools.weather import fetch_forecast
from app.database import SessionLocal
from app.models import TrainingProgram, UserProfile

logger = logging.getLogger(__name__)


def handle_create_program(
    user_id: int, step_callback=None, trace_id: str | None = None
) -> str:
    """Create a full training program for the given user.

    Reads the user profile from DB, runs 4 LLM calls for creative
    coaching decisions, builds the multi-week schedule, and saves to DB.

    Parameters
    ----------
    user_id : int
        The athlete's user profile ID.
    step_callback : callable, optional
        Function called with (step_label: str) at each pipeline stage.
        Used by the WebSocket handler to stream progress to the client.

    Returns
    -------
    str
        Markdown-formatted response with program summary and
        ``[PROGRAM_ID:X]`` marker for the frontend.
    """

    def _notify(msg: str):
        if step_callback:
            step_callback(msg)

    db = SessionLocal()
    try:
        # ---- Load profile ----
        profile = db.query(UserProfile).filter(UserProfile.id == user_id).first()
        if not profile:
            return f"Erreur : profil utilisateur non trouvé (id={user_id})."

        # Check for existing active program
        active = (
            db.query(TrainingProgram)
            .filter(
                TrainingProgram.user_id == user_id,
                TrainingProgram.status == "active",
            )
            .first()
        )
        if active:
            return (
                "Tu as déjà un programme actif ! "
                "Si tu veux un nouveau programme, demande-moi d'abord "
                "de mettre en pause ou supprimer le programme actuel."
            )

        level = profile.level or "beginner"
        goal = profile.goal or "10km"
        target_date_str = ""
        if profile.target_date:
            target_date_str = profile.target_date.strftime("%Y-%m-%d")
        else:
            target_date_str = (datetime.now() + timedelta(weeks=12)).strftime(
                "%Y-%m-%d"
            )
        availability_raw = profile.availability_days or '["lundi","mercredi","samedi"]'
        injuries = profile.injuries or "aucune"
        city = profile.location_city or ""

    finally:
        db.close()

    # ---- Compute derived values ----
    parsed_days = _parse_days(availability_raw)
    days_str = ", ".join(parsed_days)
    logger.info(
        "Profile loaded: availability_raw=%r, parsed_days=%s",
        availability_raw,
        parsed_days,
    )

    target_dt = datetime.strptime(target_date_str, "%Y-%m-%d")
    today = datetime.now()
    start_dt = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
    total_days = (target_dt - start_dt).days
    total_weeks = max(total_days // 7, 2)
    total_weeks = min(total_weeks, 24)

    # ---- Fetch weather for week 1 (Python, no LLM) ----
    weather_lines = ""
    weather_summary = ""
    if city:
        forecast = fetch_forecast(city, days=7)
        logger.info(
            "Weather fetch for '%s': %d days returned",
            city,
            len(forecast) if forecast else 0,
        )
        if forecast:
            lines = []
            for day in forecast:
                lines.append(
                    f"  {day['day'].capitalize()} {day['date']}: "
                    f"{day['weather']}, {day['temp_min']}-{day['temp_max']}°C, "
                    f"pluie {day['precipitation_mm']}mm, vent {day['wind_kmh']}km/h"
                )
            weather_lines = "\n".join(lines)
            weather_summary = (
                f"Météo à {city.capitalize()} cette semaine:\n" + weather_lines
            )

    logger.info(
        "Creating program: level=%s, goal=%s, weeks=%d, available=%s, city=%s",
        level,
        goal,
        total_weeks,
        days_str,
        city or "none",
    )

    # ==================================================================
    # LLM CALL 1: Choose training days (LLM decides freely)
    # ==================================================================
    _notify("Analyse de ton profil et choix des jours d'entraînement...")

    step1_prompt = f"""\
Tu es un coach de course à pied. Un coureur te demande de créer son programme.

Profil:
- Niveau: {level}
- Objectif: {goal}
- Durée de préparation: {total_weeks} semaines
- Jours disponibles: {days_str}
- Blessures/limitations: {injuries}

Choisis combien de jours par semaine ce coureur doit s'entraîner et lesquels.
Pense à inclure des jours de repos suffisants pour la récupération.

Réponds UNIQUEMENT en JSON:
{{"nb_sessions": 3, "training_days": ["lundi", "mercredi", "samedi"], "rest_days": ["mardi", "jeudi", "vendredi", "dimanche"]}}"""

    step1 = call_llm_json(
        [{"role": "user", "content": step1_prompt}],
        system="Tu es un coach de course à pied expert. Réponds uniquement en JSON valide.",
        temperature=0.3,
        num_ctx=2048,
        metadata={
            "trace_id": trace_id,
            "trace_name": "create_program",
            "generation_name": "step1_choose_days",
            "tags": ["create_program", "step-1"],
        }
        if trace_id
        else None,
    )

    if step1 and "training_days" in step1:
        training_days = [
            d.lower().strip()
            for d in step1["training_days"]
            if d.lower().strip() in DAY_INDEX
        ]
        # Fallback: ensure at least 2 training days
        if len(training_days) < 2:
            training_days = parsed_days[:3]
        rest_days = [d for d in DAY_INDEX if d not in training_days]
    else:
        logger.warning("Step 1 failed, using 3 default days")
        training_days = parsed_days[:3]
        rest_days = [d for d in DAY_INDEX if d not in training_days]

    n_sessions = len(training_days)
    logger.info("Step 1 — %d training days: %s", n_sessions, training_days)
    _notify(
        f"Jours choisis : {', '.join(d.capitalize() for d in training_days)} "
        f"({n_sessions} séances/semaine)"
    )

    # ==================================================================
    # LLM CALL 2: Define sessions (types, distances, paces)
    #             Weather-aware: adapt to week 1 forecast
    # ==================================================================
    _notify("Définition des séances pour chaque jour...")

    pace_guide = {
        "beginner": "entre 6:00 et 7:30/km",
        "intermediate": "entre 4:30 et 6:30/km",
        "advanced": "entre 3:45 et 5:30/km",
        "expert": "entre 3:15 et 5:00/km",
    }
    dist_guide = {
        "beginner": "entre 3 et 8 km",
        "intermediate": "entre 5 et 15 km",
        "advanced": "entre 6 et 22 km",
        "expert": "entre 8 et 30 km",
    }

    weather_block = ""
    weather_instruction = ""
    if weather_lines:
        weather_block = f"\nMétéo prévue pour la semaine 1:\n{weather_lines}\n"
        weather_instruction = (
            "\nIMPORTANT météo: si un jour d'entraînement tombe un jour de forte "
            "pluie (>5mm) ou vent fort (>40km/h), programme une séance recovery "
            "ou réduis la distance ce jour-là. Justifie ton choix."
        )

    days_list_str = ", ".join(training_days)
    step2_prompt = f"""\
Coureur niveau {level} préparant un {goal} en {total_weeks} semaines.
Blessures: {injuries}
{weather_block}
Génère EXACTEMENT {n_sessions} sessions, une par jour parmi: {days_list_str}.
Pas plus, pas moins. Chaque jour doit apparaître exactement une fois.

Pour chaque session, choisis:
- type: easy_run, tempo, interval, long_run ou recovery
- km: distance {dist_guide.get(level, "entre 3 et 10 km")}
- pace: allure {pace_guide.get(level, "entre 5:00 et 7:00/km")} au format "M:SS"

Règles:
- Place le long_run le week-end si possible
- Varie les types (pas que du easy_run)
- Inclus au moins 1 recovery si 4+ jours
{weather_instruction}

JSON: {{"sessions": [{{"day": "lundi", "type": "easy_run", "km": 5, "pace": "6:30"}}, ...]}}"""

    step2 = call_llm_json(
        [{"role": "user", "content": step2_prompt}],
        system="Tu es un coach de course à pied expert. Réponds uniquement en JSON valide.",
        temperature=0.2,
        num_ctx=4096,
        metadata={
            "trace_id": trace_id,
            "trace_name": "create_program",
            "generation_name": "step2_define_sessions",
            "tags": ["create_program", "step-2"],
        }
        if trace_id
        else None,
    )

    if step2 and "sessions" in step2:
        # Post-filter: keep only sessions on LLM-chosen training days
        raw_sessions = step2["sessions"]
        filtered = []
        seen_days = set()
        for s in raw_sessions:
            day = str(s.get("day", "")).lower().strip()
            if day in training_days and day not in seen_days:
                filtered.append(s)
                seen_days.add(day)

        # Fill missing days with a fallback session
        for day in training_days:
            if day not in seen_days:
                logger.warning("Step 2 missing day '%s', adding fallback easy_run", day)
                filtered.append(
                    {"day": day, "type": "easy_run", "km": 4, "pace": "6:30"}
                )
                seen_days.add(day)

        step2["sessions"] = filtered

        # Log what we kept
        for s in step2["sessions"]:
            stype = s.get("type", "?")
            name = SESSION_NAMES_FR.get(stype, stype)
            logger.info(
                "  Step 2 — %s: %s, %s km @ %s",
                s.get("day", "?"),
                name,
                s.get("km", "?"),
                s.get("pace", "?"),
            )
        logger.info(
            "Step 2 — kept %d/%d sessions (training_days: %s)",
            len(filtered),
            len(raw_sessions),
            training_days,
        )
    else:
        logger.warning("Step 2 failed, will use fallback")

    _notify("Séances définies. Planification de la progression...")

    # ==================================================================
    # LLM CALL 3: Plan weekly loads for ALL weeks
    #             LLM decides the periodization for every single week
    # ==================================================================
    step3_prompt = f"""\
Tu planifies un programme de course de {total_weeks} semaines pour un coureur \
de niveau {level} préparant un {goal}.
Séances par semaine: {n_sessions}
Date de la course: {target_date_str}
Blessures: {injuries}

Pour CHAQUE semaine (de 1 à {total_weeks}), choisis:
- theme: le type de semaine
  * "base" = introduction/adaptation, volume normal (100%)
  * "build" = progression, volume augmenté (105-120%)
  * "deload" = récupération, volume réduit (70-85%)
  * "taper" = affûtage avant la course (55-75%)
  * "race" = semaine de la course (40-55%)
- volume_pct: pourcentage du volume de base (ex: 100, 110, 80...)

Règles de périodisation:
- Commence par 1-2 semaines "base" pour installer la routine
- Alterne des semaines "build" avec 1 semaine "deload" toutes les 3-4 semaines
- Les 1-2 dernières semaines avant la course doivent être "taper" ou "race"
- La dernière semaine est "race" (volume très réduit)
- L'augmentation de volume ne doit jamais dépasser +10% par semaine

JSON: {{"weeks": [{{"week": 1, "theme": "base", "volume_pct": 100}}, {{"week": 2, "theme": "build", "volume_pct": 105}}, ...]}}"""

    step3 = call_llm_json(
        [{"role": "user", "content": step3_prompt}],
        system="Tu es un coach de course à pied expert en périodisation. Réponds uniquement en JSON valide.",
        temperature=0.3,
        num_ctx=4096,
        metadata={
            "trace_id": trace_id,
            "trace_name": "create_program",
            "generation_name": "step3_weekly_loads",
            "tags": ["create_program", "step-3"],
        }
        if trace_id
        else None,
    )

    # Extract weekly plan from LLM response
    weekly_plan = None
    if step3 and "weeks" in step3:
        weekly_plan = step3["weeks"]
        # Validate: must have entries, each with week/theme/volume_pct
        valid_themes = {"base", "build", "deload", "taper", "race"}
        validated = []
        for w in weekly_plan:
            if isinstance(w, dict) and "volume_pct" in w:
                theme = str(w.get("theme", "base")).lower().strip()
                if theme not in valid_themes:
                    theme = "base"
                vol = w.get("volume_pct", 100)
                try:
                    vol = int(vol)
                    vol = max(30, min(vol, 150))  # Minimal safety bounds
                except (ValueError, TypeError):
                    vol = 100
                validated.append(
                    {
                        "week": w.get("week", len(validated) + 1),
                        "theme": theme,
                        "volume_pct": vol,
                    }
                )
        if len(validated) >= total_weeks:
            weekly_plan = validated[:total_weeks]
        else:
            logger.warning(
                "Step 3 returned %d weeks, expected %d — padding with 'build'",
                len(validated),
                total_weeks,
            )
            # Pad missing weeks
            while len(validated) < total_weeks:
                validated.append(
                    {
                        "week": len(validated) + 1,
                        "theme": "build",
                        "volume_pct": 100 + len(validated) * 3,
                    }
                )
            weekly_plan = validated[:total_weeks]

        # Log the periodization
        for w in weekly_plan:
            logger.info(
                "  Step 3 — Week %d: %s (%d%%)",
                w["week"],
                w["theme"],
                w["volume_pct"],
            )
    else:
        logger.warning("Step 3 failed, using fallback periodization")
        weekly_plan = None

    _notify(
        "Progression planifiée sur {} semaines. Construction du programme...".format(
            total_weeks
        )
    )

    # ==================================================================
    # Assemble plan, build full program, save to DB
    # ==================================================================
    if step2 and "sessions" in step2:
        plan = {"sessions": step2["sessions"]}
    else:
        # Deterministic fallback
        from app.agent.tools.generate_program import _fallback_plan

        plan = _fallback_plan(level, goal, training_days, n_sessions)

    # Minimal validation (types, pace format, positive distances)
    # CRITICAL: use training_days (LLM's choice), NOT parsed_days (DB availability)
    plan = _validate_plan(plan, level, training_days, n_sessions)

    # Attach weekly plan if LLM provided it
    if weekly_plan:
        plan["weekly_plan"] = weekly_plan

    # Build multi-week program
    program = build_program_from_plan(
        plan, level, goal, target_date_str, total_weeks, weather_summary
    )

    # Save to DB
    program_id = _save_program_to_db(user_id, program)

    _notify("Programme sauvegardé ! Rédaction de la présentation...")

    # ==================================================================
    # LLM CALL 4: Full presentation — LLM writes freely
    #   The LLM receives all the data and has total creative freedom
    #   over how to present the program to the athlete.
    # ==================================================================

    week1 = [s for s in program.get("sessions", []) if s.get("week") == 1]
    total_km_week1 = sum(s.get("distance_km", 0) for s in week1)

    rest_days_list = program.get("rest_days", [])
    rest_str = (
        ", ".join(d.capitalize() for d in rest_days_list) if rest_days_list else "aucun"
    )

    # Build data summary for the LLM (not shown to user — just context)
    week1_details = "\n".join(
        f"  - {s.get('day_of_week', '?').capitalize()}: "
        f"{SESSION_NAMES_FR.get(s.get('session_type', ''), '?')} "
        f"({s.get('distance_km', '?')} km, allure {s.get('target_pace', '?')})"
        for s in week1
    )

    periodization_details = ""
    if weekly_plan:
        theme_fr_map = {
            "base": "Base",
            "build": "Construction",
            "deload": "Récupération",
            "taper": "Affûtage",
            "race": "Course",
        }
        period_lines = []
        i = 0
        while i < len(weekly_plan):
            theme = weekly_plan[i]["theme"]
            start_week = weekly_plan[i]["week"]
            j = i + 1
            while j < len(weekly_plan) and weekly_plan[j]["theme"] == theme:
                j += 1
            end_week = weekly_plan[j - 1]["week"]
            theme_name = theme_fr_map.get(theme, theme.capitalize())
            vol_range = f"{weekly_plan[i]['volume_pct']}%"
            if i != j - 1:
                vol_range = f"{weekly_plan[i]['volume_pct']}-{weekly_plan[j - 1]['volume_pct']}%"
            if start_week == end_week:
                period_lines.append(
                    f"  - Semaine {start_week}: {theme_name} ({vol_range})"
                )
            else:
                period_lines.append(
                    f"  - Semaines {start_week}-{end_week}: {theme_name} ({vol_range})"
                )
            i = j
        periodization_details = "\n".join(period_lines)

    weather_note = ""
    if weather_summary:
        weather_note = f"\nMétéo semaine 1:\n{weather_lines}\n"

    step4_prompt = f"""\
Voici les données du programme que tu viens de créer. Présente-le à l'athlète.

DONNÉES:
- Objectif: {goal}
- Niveau: {level}
- Durée: {total_weeks} semaines
- Séances/semaine: {n_sessions}
- Jours d'entraînement: {", ".join(d.capitalize() for d in training_days)}
- Jours de repos: {rest_str}
- Date de course: {target_date_str}
- Volume semaine 1: {total_km_week1:.1f} km

Séances de la semaine 1:
{week1_details}

Périodisation:
{periodization_details}
{weather_note}

CONSIGNES:
- Tu as une TOTALE liberté sur la forme : utilise du markdown (tableaux, listes, gras, titres...)
- Présente le programme de façon claire et complète
- Inclus un tableau récapitulatif de la semaine 1
- Explique tes choix de coach : pourquoi ces jours, ces types de séances, cette progression
- Parle de la périodisation de façon naturelle
- Si météo, explique comment tu as adapté
- Tutoie l'athlète, sois enthousiaste et passionné 🏃💪🔥
- Utilise des emojis pour rendre ça vivant
- Ne signe pas le message
- IMPORTANT: utilise les noms français des séances (Course facile, Tempo, Fractionné, Sortie longue, Récupération), JAMAIS les identifiants techniques (easy_run, long_run, etc.)"""

    try:
        final_response = call_llm(
            [{"role": "user", "content": step4_prompt}],
            system=(
                "Tu es un coach de course à pied passionné. "
                "Tu présentes un programme d'entraînement que tu viens de créer. "
                "Tu as une totale liberté créative sur la mise en forme. "
                "Écris en français, tutoie, sois enthousiaste et naturel. "
                "Utilise du markdown pour structurer (tableaux, titres, gras, listes). "
                "Ne signe jamais."
            ),
            temperature=0.7,
            num_ctx=4096,
            metadata={
                "trace_id": trace_id,
                "trace_name": "create_program",
                "generation_name": "step4_presentation",
                "tags": ["create_program", "step-4"],
            }
            if trace_id
            else None,
        )
        # Clean any unwanted signature
        for sig in ["Coach UsAIn", "UsAIn Bot", "— UsAIn", "- UsAIn", "Ton coach"]:
            final_response = final_response.replace(sig, "").strip()
    except Exception as e:
        logger.error("Step 4 (presentation) failed: %s — using fallback", e)
        # Fallback: basic Python-generated summary
        final_response = f"## Programme créé : Préparation {goal}\n\n"
        final_response += f"**{total_weeks} semaines** | **{n_sessions} séances/semaine** | Niveau : **{level}**\n\n"
        final_response += "| Jour | Séance | Distance | Allure |\n|------|--------|----------|--------|\n"
        for s in week1:
            day = s.get("day_of_week", "").capitalize()
            name = SESSION_NAMES_FR.get(s.get("session_type", ""), "Séance")
            dist = s.get("distance_km", 0)
            pace = s.get("target_pace", "")
            final_response += f"| {day} | {name} | {dist} km | {pace} |\n"

    return final_response
