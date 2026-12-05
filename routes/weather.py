import requests
import hashlib
import json
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Optional

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# simple in-memory cache for weather responses (cleared on restart, which is fine for serverless)
_weather_cache: dict[str, tuple[datetime, dict]] = {}
CACHE_TTL_MINUTES = 15


def _cache_key(lats: str, lons: str, params_hash: str) -> str:
    return hashlib.md5(f"{lats}|{lons}|{params_hash}".encode()).hexdigest()


def _get_cached(key: str) -> Optional[dict]:
    if key in _weather_cache:
        cached_at, data = _weather_cache[key]
        if datetime.now() - cached_at < timedelta(minutes=CACHE_TTL_MINUTES):
            return data
        del _weather_cache[key]
    return None


def _set_cached(key: str, data: dict):
    _weather_cache[key] = (datetime.now(), data)
    # prevent unbounded growth
    if len(_weather_cache) > 100:
        oldest = min(_weather_cache.keys(), key=lambda k: _weather_cache[k][0])
        del _weather_cache[oldest]


def fetch_weather_for_checkpoints(checkpoints: list[dict], departure: datetime = None) -> tuple[list[dict], list[dict]]:
    """
    Fetch hourly forecast for all checkpoint coordinates.
    Open-Meteo allows batching many coordinates in one request.
    
    Returns (checkpoints, raw_weather_data) so we can reuse it for the heatmap grid.
    """
    if not checkpoints:
        return [], []
    
    batch_size = 50
    all_weather = []
    
    for i in range(0, len(checkpoints), batch_size):
        batch = checkpoints[i:i + batch_size]
        weather_data = _fetch_batch(batch, forecast_days=3)
        all_weather.extend(weather_data)
    
    for cp, weather in zip(checkpoints, all_weather):
        cp["weather"] = _extract_weather_at_eta(weather, cp["eta"])
    
    return checkpoints, all_weather


def _fetch_batch(checkpoints: list[dict], forecast_days: int = 3, forecast_hours: int = None) -> list[dict]:
    """Fetch weather for a batch of coordinates with caching."""
    lats = ",".join(str(round(cp["lat"], 4)) for cp in checkpoints)
    lons = ",".join(str(round(cp["lon"], 4)) for cp in checkpoints)
    
    params = {
        "latitude": lats,
        "longitude": lons,
        "hourly": "wind_gusts_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "auto"
    }
    if forecast_hours:
        params["forecast_hours"] = forecast_hours
    else:
        params["forecast_days"] = forecast_days
    
    params_hash = hashlib.md5(json.dumps(params, sort_keys=True).encode()).hexdigest()[:8]
    cache_key = _cache_key(lats, lons, params_hash)
    
    cached = _get_cached(cache_key)
    if cached:
        return cached if isinstance(cached, list) else [cached]
    
    # Using wind_gusts_10m rather than wind_speed_10m because gusts better represent
    # peak danger to trucks - a 55mph gust can tip a high-profile truck even if
    # sustained wind is lower. This is the more conservative/safer choice.
    resp = requests.get(OPEN_METEO_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    
    _set_cached(cache_key, data)
    
    if isinstance(data, list):
        return data
    return [data]


def _extract_weather_at_eta(weather_data: dict, eta: datetime) -> dict:
    """
    Find the forecast hour matching the ETA (rounded to nearest hour).
    """
    hourly = weather_data.get("hourly", {})
    times = hourly.get("time", [])
    wind_gusts = hourly.get("wind_gusts_10m", [])
    rain = hourly.get("rain", [])
    showers = hourly.get("showers", [])
    snowfall = hourly.get("snowfall", [])
    
    if not times:
        return {"wind_mph": 0, "rain_in_hr": 0, "snow_in_hr": 0}
    
    # round to nearest hour
    if eta.minute >= 30:
        eta_rounded = eta.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    else:
        eta_rounded = eta.replace(minute=0, second=0, microsecond=0)
    
    eta_str = eta_rounded.strftime("%Y-%m-%dT%H:00")
    try:
        idx = times.index(eta_str)
    except ValueError:
        idx = _find_nearest_hour(times, eta_rounded)
    
    wind = wind_gusts[idx] if idx < len(wind_gusts) else 0
    # rain = rain + showers (showers are convective rain, excluded from "rain")
    rain_val = (rain[idx] if idx < len(rain) else 0) or 0
    showers_val = (showers[idx] if idx < len(showers) else 0) or 0
    snow_val = (snowfall[idx] if idx < len(snowfall) else 0) or 0
    
    return {
        "wind_mph": wind or 0,
        "rain_in_hr": rain_val + showers_val,
        "snow_in_hr": snow_val
    }


def _find_nearest_hour(times: list[str], target: datetime) -> int:
    """Find index of the nearest hour in the forecast."""
    best_idx = 0
    best_diff = float('inf')
    
    for i, t in enumerate(times):
        try:
            forecast_time = datetime.fromisoformat(t)
            diff = abs((forecast_time - target).total_seconds())
            if diff < best_diff:
                best_diff = diff
                best_idx = i
        except ValueError:
            continue
    
    return best_idx


def extract_weather_at_offset(weather_data: dict, departure: datetime,
                               eta_offset_hours: float, hour_shift: int) -> dict:
    """
    Get weather for a checkpoint at a given departure shift.
    
    The effective forecast hour = departure + hour_shift + eta_offset (time to reach checkpoint).
    """
    hourly = weather_data.get("hourly", {})
    times = hourly.get("time", [])
    wind_gusts = hourly.get("wind_gusts_10m", [])
    rain = hourly.get("rain", [])
    showers = hourly.get("showers", [])
    snowfall = hourly.get("snowfall", [])
    
    if not times:
        return {"wind_mph": 0, "rain_in_hr": 0, "snow_in_hr": 0}
    
    # target time = departure + shift + eta_offset
    target = departure + timedelta(hours=hour_shift + eta_offset_hours)
    
    # round to nearest hour
    if target.minute >= 30:
        target_rounded = target.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    else:
        target_rounded = target.replace(minute=0, second=0, microsecond=0)
    
    target_str = target_rounded.strftime("%Y-%m-%dT%H:00")
    try:
        idx = times.index(target_str)
    except ValueError:
        idx = _find_nearest_hour(times, target_rounded)
    
    wind = wind_gusts[idx] if idx < len(wind_gusts) else 0
    rain_val = (rain[idx] if idx < len(rain) else 0) or 0
    showers_val = (showers[idx] if idx < len(showers) else 0) or 0
    snow_val = (snowfall[idx] if idx < len(snowfall) else 0) or 0
    
    return {
        "wind_mph": wind or 0,
        "rain_in_hr": rain_val + showers_val,
        "snow_in_hr": snow_val
    }


def build_checkpoint_heatmap_grid(checkpoints: list[dict], raw_weather: list[dict],
                                   departure: datetime, load_lb: float) -> list[list[int]]:
    """
    Build a 48-hour risk grid for each checkpoint.
    
    Returns a list (per checkpoint) of 48 risk levels (0-4), one per hour offset from departure.
    Uses the same risk + load rules as the main checkpoint classification.
    """
    from .risk import classify_checkpoint_risk
    
    grid = []
    
    for i, cp in enumerate(checkpoints):
        if i >= len(raw_weather):
            grid.append([0] * 48)
            continue
        
        # hours from departure to reach this checkpoint
        eta_offset = cp["distance_miles"] / 50.0  # rough estimate ~50mph avg
        
        hourly_risks = []
        for hour_shift in range(48):
            weather = extract_weather_at_offset(raw_weather[i], departure, eta_offset, hour_shift)
            risk_data = classify_checkpoint_risk(weather, load_lb)
            hourly_risks.append(risk_data["overall_risk"])
        
        grid.append(hourly_risks)
    
    return grid


def fetch_corridor_weather(routes: list[dict], departure: datetime) -> dict:
    """
    Fetch 48-hour weather grid for the trip corridor.
    Returns hourly data for grid points so the frontend can render a time-slider heatmap.
    """
    all_coords = []
    for route in routes:
        all_coords.extend(route.get("geometry", []))
    
    if not all_coords:
        return {"points": [], "hours": [], "bounds": None}
    
    min_lat = min(c[0] for c in all_coords)
    max_lat = max(c[0] for c in all_coords)
    min_lon = min(c[1] for c in all_coords)
    max_lon = max(c[1] for c in all_coords)
    
    padding = 0.5
    min_lat -= padding
    max_lat += padding
    min_lon -= padding
    max_lon += padding
    
    grid_spacing = 0.4
    grid_points = []
    
    lat = min_lat
    while lat <= max_lat:
        lon = min_lon
        while lon <= max_lon:
            grid_points.append({"lat": round(lat, 4), "lon": round(lon, 4)})
            lon += grid_spacing
        lat += grid_spacing
    
    if len(grid_points) > 80:
        step = len(grid_points) // 80
        grid_points = grid_points[::step][:80]
    
    # fetch with caching
    weather_data = _fetch_batch(grid_points, forecast_hours=48)
    
    heatmap_points = []
    for i, point in enumerate(grid_points):
        if i >= len(weather_data):
            break
        
        hourly = weather_data[i].get("hourly", {})
        times = hourly.get("time", [])
        
        point_data = {
            "lat": point["lat"],
            "lon": point["lon"],
            "hourly": []
        }
        
        for j, t in enumerate(times[:48]):
            wind = hourly.get("wind_gusts_10m", [])[j] if j < len(hourly.get("wind_gusts_10m", [])) else 0
            rain_val = hourly.get("rain", [])[j] if j < len(hourly.get("rain", [])) else 0
            showers_val = hourly.get("showers", [])[j] if j < len(hourly.get("showers", [])) else 0
            snow_val = hourly.get("snowfall", [])[j] if j < len(hourly.get("snowfall", [])) else 0
            
            point_data["hourly"].append({
                "hour": j,
                "time": t,
                "wind_mph": wind or 0,
                "rain_in_hr": (rain_val or 0) + (showers_val or 0),
                "snow_in_hr": snow_val or 0
            })
        
        heatmap_points.append(point_data)
    
    return {
        "departure": departure.isoformat(),
        "points": heatmap_points,
        "bounds": {
            "min_lat": min_lat,
            "max_lat": max_lat,
            "min_lon": min_lon,
            "max_lon": max_lon
        }
    }
