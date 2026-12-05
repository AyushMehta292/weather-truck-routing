import requests
from functools import lru_cache

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"


@lru_cache(maxsize=256)
def geocode(place: str) -> tuple[float, float] | None:
    """Convert place name to (lat, lon) using Nominatim."""
    resp = requests.get(
        NOMINATIM_URL,
        params={"q": place, "format": "json", "limit": 1},
        headers={"User-Agent": "weather-truck-routing/1.0"},
        timeout=10
    )
    resp.raise_for_status()
    results = resp.json()
    if not results:
        return None
    return float(results[0]["lat"]), float(results[0]["lon"])
