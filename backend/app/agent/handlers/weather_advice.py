"""Weather advice handler.

Fetches the weather forecast for the user's city and asks the LLM
to provide running-specific advice based on the conditions.

LLM calls: 1
"""

import logging

from app.agent.llm import call_llm
from app.agent.tools.weather import fetch_forecast
from app.database import SessionLocal
from app.models import UserProfile

logger = logging.getLogger(__name__)


def handle_weather_advice(
    user_id: int,
    user_message: str,
    history: list[dict],
    trace_id: str | None = None,
) -> str:
    """Fetch weather and generate running advice.

    Parameters
    ----------
    user_id : int
        The athlete's user profile ID.
    user_message : str
        The user's message (may specify a city or date).
    history : list[dict]
        Recent conversation history.

    Returns
    -------
    str
        Markdown-formatted weather forecast with running advice.
    """
    # Load city from profile
    db = SessionLocal()
    try:
        profile = db.query(UserProfile).filter(UserProfile.id == user_id).first()
        city = profile.location_city if profile else ""
    finally:
        db.close()

    if not city:
        city = "Paris"  # default fallback

    # Fetch 7-day forecast (Python, no LLM)
    forecast = fetch_forecast(city, days=7)

    if not forecast:
        return (
            f"Désolé, je n'ai pas pu récupérer la météo pour **{city}**. "
            "Vérifie le nom de ta ville dans ton profil et réessaie."
        )

    # Build forecast summary for the LLM
    forecast_lines = []
    for day in forecast:
        forecast_lines.append(
            f"- {day['day'].capitalize()} {day['date']}: "
            f"{day['weather']}, {day['temp_min']}–{day['temp_max']}°C, "
            f"pluie {day['precipitation_mm']}mm, vent {day['wind_kmh']}km/h"
        )
    forecast_text = "\n".join(forecast_lines)

    # ==================================================================
    # LLM CALL: Generate running advice based on weather
    # ==================================================================
    prompt = f"""\
L'athlète demande: "{user_message}"

Voici les prévisions météo à {city.capitalize()} pour les prochains jours:
{forecast_text}

Donne des conseils de course adaptés à la météo:
- Quels jours sont idéaux pour courir ?
- Quels jours faut-il éviter ou adapter ?
- Conseils d'équipement (vêtements, hydratation)
- Horaires recommandés si chaleur ou froid extrême

Réponds en français avec du Markdown. Inclus un tableau récapitulatif."""

    try:
        response = call_llm(
            [{"role": "user", "content": prompt}],
            system=(
                "Tu es UsAIn Bot, un coach de course à pied expert en météo. "
                "Tu donnes des conseils pratiques et précis pour courir dans "
                "toutes les conditions. Réponds en français avec du Markdown."
            ),
            temperature=0.7,
            num_ctx=4096,
            metadata={
                "trace_id": trace_id,
                "trace_name": "weather_advice",
                "generation_name": "weather_advice",
                "tags": ["weather"],
            }
            if trace_id
            else None,
        )
        return response
    except Exception as e:
        logger.error("Weather advice handler failed: %s", e)
        # Fallback: return raw forecast
        return (
            f"## Météo à {city.capitalize()}\n\n"
            f"{forecast_text}\n\n"
            "*Conseil général: adaptez votre équipement aux conditions.*"
        )
