"""Weather utilities and reusable forecast fetcher.

Uses Open-Meteo (free, no API key) for geocoding + 7-day forecast.
The ``fetch_forecast`` function is called by handlers (create_program,
modify_program, weather_advice).

The ``WeatherTool`` smolagents class has been removed — weather queries
are now handled by ``agent.handlers.weather_advice``.
"""

import json
import logging
import urllib.request
import urllib.parse
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# WMO weather code descriptions in French
WEATHER_DESCRIPTIONS: dict[int, str] = {
    0: "Ciel dégagé",
    1: "Peu nuageux",
    2: "Partiellement nuageux",
    3: "Couvert",
    45: "Brouillard",
    48: "Brouillard givrant",
    51: "Bruine légère",
    53: "Bruine modérée",
    55: "Bruine forte",
    61: "Pluie légère",
    63: "Pluie modérée",
    65: "Pluie forte",
    71: "Neige légère",
    73: "Neige modérée",
    75: "Neige forte",
    80: "Averses légères",
    81: "Averses modérées",
    82: "Averses violentes",
    95: "Orage",
    96: "Orage avec grêle légère",
    99: "Orage avec grêle forte",
}

DAY_NAMES_FR = {
    0: "lundi",
    1: "mardi",
    2: "mercredi",
    3: "jeudi",
    4: "vendredi",
    5: "samedi",
    6: "dimanche",
}


# ---------------------------------------------------------------------------
# Reusable helpers (used by generate_program and the agent tool)
# ---------------------------------------------------------------------------


def _geocode(city: str) -> tuple[float, float]:
    """Get latitude and longitude for a city using Open-Meteo geocoding API."""
    url = (
        "https://geocoding-api.open-meteo.com/v1/search"
        f"?name={urllib.parse.quote(city)}&count=1&language=fr"
    )
    with urllib.request.urlopen(url, timeout=10) as response:
        data = json.loads(response.read().decode())
    if "results" not in data or len(data["results"]) == 0:
        raise ValueError(f"City not found: {city}")
    result = data["results"][0]
    return result["latitude"], result["longitude"]


def fetch_forecast(city: str, days: int = 7) -> list[dict]:
    """Fetch multi-day weather forecast for a city.

    Returns a list of daily dicts:
      [{"date": "2026-04-07", "day": "lundi", "temp_max": 18, "temp_min": 8,
        "precipitation_mm": 2.1, "wind_kmh": 15, "weather": "Pluie légère"}, ...]

    Returns an empty list on error (never raises).
    """
    try:
        lat, lon = _geocode(city)
        start = datetime.now().strftime("%Y-%m-%d")
        end = (datetime.now() + timedelta(days=days - 1)).strftime("%Y-%m-%d")

        url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={lat}&longitude={lon}"
            f"&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,"
            f"windspeed_10m_max,weathercode"
            f"&start_date={start}&end_date={end}"
            f"&timezone=Europe/Paris"
        )

        with urllib.request.urlopen(url, timeout=10) as response:
            data = json.loads(response.read().decode())

        daily = data["daily"]
        result = []
        for i in range(len(daily["time"])):
            dt = datetime.strptime(daily["time"][i], "%Y-%m-%d")
            code = daily["weathercode"][i]
            result.append(
                {
                    "date": daily["time"][i],
                    "day": DAY_NAMES_FR[dt.weekday()],
                    "temp_max": daily["temperature_2m_max"][i],
                    "temp_min": daily["temperature_2m_min"][i],
                    "precipitation_mm": daily["precipitation_sum"][i],
                    "wind_kmh": daily["windspeed_10m_max"][i],
                    "weather": WEATHER_DESCRIPTIONS.get(code, "Inconnu"),
                }
            )
        return result
    except Exception as e:
        logger.warning("Failed to fetch weather for %s: %s", city, e)
        return []


def _build_recommendation(
    temp_max: float,
    temp_min: float,
    precipitation: float,
    wind: float,
) -> str:
    """Build a running recommendation based on weather conditions."""
    parts: list[str] = []

    if precipitation > 5:
        parts.append("Pluie prévue. Envisagez une séance en intérieur ou reportez.")
    elif precipitation > 0:
        parts.append(
            "Légères précipitations. Courir est possible avec un équipement adapté."
        )
    else:
        parts.append("Conditions idéales pour courir.")

    if temp_max > 30:
        parts.append(
            "Attention à la chaleur : hydratez-vous et courez tôt le matin "
            "ou tard le soir."
        )
    elif temp_min < 0:
        parts.append(
            "Températures négatives : couvrez-vous bien et échauffez-vous "
            "plus longtemps."
        )

    if wind > 40:
        parts.append("Vent fort : préférez un parcours abrité.")

    return " ".join(parts)
