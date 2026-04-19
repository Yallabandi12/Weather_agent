from google.adk.agents.llm_agent import Agent
import requests


def get_weather_report(location_query: str) -> dict:
    """
    Fetches a weather report for a city, postal code, or county name.

    Steps:
    1. Convert the user input into a real place using Open-Meteo Geocoding API.
    2. Extract latitude and longitude from the best matching result.
    3. Call Open-Meteo Forecast API using those coordinates.
    4. Return a clean weather summary dictionary.
    """

    if not location_query or not location_query.strip():
        return {
            "status": "error",
            "message": "Please provide a city, ZIP/postal code, or county name."
        }

    try:
        # -----------------------------
        # Step 1: Geocoding API call
        # -----------------------------
        geocode_url = "https://geocoding-api.open-meteo.com/v1/search"
        geocode_params = {
            "name": location_query.strip(),
            "count": 5,
            "language": "en",
            "format": "json"
        }

        geo_response = requests.get(geocode_url, params=geocode_params, timeout=20)
        geo_response.raise_for_status()
        geo_data = geo_response.json()

        results = geo_data.get("results", [])
        if not results:
            return {
                "status": "error",
                "message": f"I could not find a location match for '{location_query}'. Try adding state or country."
            }

        # Use the first/best match
        best = results[0]

        latitude = best["latitude"]
        longitude = best["longitude"]
        resolved_name = best.get("name", "Unknown")
        admin1 = best.get("admin1", "")
        country = best.get("country", "")
        timezone = best.get("timezone", "auto")

        resolved_location = ", ".join(
            part for part in [resolved_name, admin1, country] if part
        )

        # -----------------------------
        # Step 2: Weather API call
        # -----------------------------
        forecast_url = "https://api.open-meteo.com/v1/forecast"
        forecast_params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": ",".join([
                "temperature_2m",
                "relative_humidity_2m",
                "apparent_temperature",
                "precipitation",
                "weather_code",
                "wind_speed_10m",
                "wind_direction_10m"
            ]),
            "daily": ",".join([
                "weather_code",
                "temperature_2m_max",
                "temperature_2m_min",
                "precipitation_probability_max"
            ]),
            "timezone": "auto",
            "forecast_days": 3
        }

        weather_response = requests.get(forecast_url, params=forecast_params, timeout=20)
        weather_response.raise_for_status()
        weather_data = weather_response.json()

        current = weather_data.get("current", {})
        daily = weather_data.get("daily", {})

        return {
            "status": "success",
            "resolved_location": resolved_location,
            "latitude": latitude,
            "longitude": longitude,
            "timezone": weather_data.get("timezone", timezone),
            "current_weather": {
                "temperature_c": current.get("temperature_2m"),
                "apparent_temperature_c": current.get("apparent_temperature"),
                "humidity_percent": current.get("relative_humidity_2m"),
                "precipitation_mm": current.get("precipitation"),
                "wind_speed_kmh": current.get("wind_speed_10m"),
                "wind_direction_deg": current.get("wind_direction_10m"),
                "weather_code": current.get("weather_code")
            },
            "forecast_3_days": [
                {
                    "date": daily.get("time", [None] * 3)[i],
                    "temp_max_c": daily.get("temperature_2m_max", [None] * 3)[i],
                    "temp_min_c": daily.get("temperature_2m_min", [None] * 3)[i],
                    "precipitation_probability_max": daily.get("precipitation_probability_max", [None] * 3)[i],
                    "weather_code": daily.get("weather_code", [None] * 3)[i],
                }
                for i in range(min(3, len(daily.get("time", []))))
            ]
        }

    except requests.RequestException as e:
        return {
            "status": "error",
            "message": f"Weather service request failed: {str(e)}"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}"
        }


root_agent = Agent(
    model="gemini-2.5-flash",
    name="weather_agent",
    description="Provides weather reports for a city, postal code, or county using live APIs.",
    instruction="""
You are a helpful weather assistant.

Your job:
- Accept a city, ZIP/postal code, or county name from the user.
- Always use the get_weather_report tool to fetch live weather.
- Never invent weather information.
- If multiple interpretations are possible, prefer the best returned API match and clearly mention the resolved location.
- Present the result in simple, readable language.
- Include:
  1. resolved location
  2. current weather
  3. 3-day forecast
- If the tool returns an error, explain it clearly and tell the user how to improve the query.
""",
    tools=[get_weather_report],
)