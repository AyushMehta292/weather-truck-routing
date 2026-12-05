import requests
import hashlib
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

_weather_cache: dict[str, tuple[datetime, dict]] = {}
CACHE_TTL_MINUTES = 15

logger = logging.getLogger(__name__)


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
    if len(_weather_cache) > 100:
        oldest = min(_weather_cache.keys(), key=lambda k: _weather_cache[k][0])
        del _weather_cache[oldest]


def fetch_weather_for_checkpoints(checkpoints: list[dict], departure: datetime) -> tuple[list[dict], list[dict]]:
    """
    Fetch hourly forecast for all checkpoint coordinates.
    Returns (checkpoints, raw_weather_data) so we can reuse it for the heatmap grid.
    """
    if not checkpoints:
        return [], []
    
    now_utc = datetime.now(timezone.utc)
    departure_utc = departure.astimezone(timezone.utc) if departure.tzinfo else departure.replace(tzinfo=timezone.utc)
    
    max_eta_hours = 0
    for cp in checkpoints:
        if isinstance(cp.get("eta"), datetime):
            eta_hours = (cp["eta"] - departure_utc).total_seconds() / 3600
            if eta_hours > max_eta_hours:
                max_eta_hours = eta_hours
    
    lead_hours = max(0, (departure_utc - now_utc).total_seconds() / 3600)
    forecast_hours = int(lead_hours + 48 + max_eta_hours + 2)
    forecast_hours = min(forecast_hours, 384)
    
    batch_size = 50
    all_weather = []
    
    for i in range(0, len(checkpoints), batch_size):
        batch = checkpoints[i:i + batch_size]
        weather_data = _fetch_batch(batch, forecast_hours=forecast_hours)
        all_weather.extend(weather_data)
    
    for cp, weather in zip(checkpoints, all_weather):
        cp["weather"] = _extract_weather_at_time(weather, cp["eta"])
    
    return checkpoints, all_weather


def _fetch_batch(checkpoints: list[dict], forecast_hours: int = 168) -> list[dict]:
    lats = ",".join(str(round(cp["lat"], 5)) for cp in checkpoints)
    lons = ",".join(str(round(cp["lon"], 5)) for cp in checkpoints)
    
    params = {
        "latitude": lats,
        "longitude": lons,
        "hourly": "wind_gusts_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "GMT",
        "forecast_hours": forecast_hours
    }
    
    params_hash = hashlib.md5(json.dumps(params, sort_keys=True).encode()).hexdigest()[:8]
    cache_key = _cache_key(lats, lons, params_hash)
    
    cached = _get_cached(cache_key)
    if cached:
        return cached if isinstance(cached, list) else [cached]
    
    for attempt in range(2):
        try:
            resp = requests.get(OPEN_METEO_URL, params=params, timeout=30)
            if resp.status_code == 429:
                if attempt == 0:
                    logger.warning("Open-Meteo rate limit hit, retrying after 2s")
                    time.sleep(2)
                    continue
            resp.raise_for_status()
            data = resp.json()
            break
        except requests.exceptions.RequestException as e:
            logger.error("Open-Meteo request failed: %s", e)
            if attempt == 0:
                time.sleep(1)
                continue
            raise
    
    _set_cached(cache_key, data)
    
    if isinstance(data, list):
        return data
    return [data]


def _extract_weather_at_time(weather_data: dict, target: datetime) -> dict:
    """Extract weather for a specific UTC time, returning None values if outside forecast window."""
    hourly = weather_data.get("hourly", {})
    times = hourly.get("time", [])
    
    if not times:
        return {"wind_mph": None, "rain_in_hr": None, "snow_in_hr": None}
    
    target_utc = target.astimezone(timezone.utc) if target.tzinfo else target.replace(tzinfo=timezone.utc)
    
    if target_utc.minute >= 30:
        target_rounded = target_utc.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    else:
        target_rounded = target_utc.replace(minute=0, second=0, microsecond=0)
    
    target_str = target_rounded.strftime("%Y-%m-%dT%H:00")
    
    try:
        idx = times.index(target_str)
    except ValueError:
        first_time = datetime.fromisoformat(times[0]).replace(tzinfo=timezone.utc)
        last_time = datetime.fromisoformat(times[-1]).replace(tzinfo=timezone.utc)
        if target_rounded < first_time or target_rounded > last_time:
            return {"wind_mph": None, "rain_in_hr": None, "snow_in_hr": None}
        idx = _find_nearest_hour(times, target_rounded)
    
    wind_gusts = hourly.get("wind_gusts_10m", [])
    rain = hourly.get("rain", [])
    showers = hourly.get("showers", [])
    snowfall = hourly.get("snowfall", [])
    
    wind = wind_gusts[idx] if idx < len(wind_gusts) else None
    rain_val = rain[idx] if idx < len(rain) else None
    showers_val = showers[idx] if idx < len(showers) else None
    snow_val = snowfall[idx] if idx < len(snowfall) else None
    
    rain_total = None
    if rain_val is not None or showers_val is not None:
        rain_total = (rain_val or 0) + (showers_val or 0)
    
    return {
        "wind_mph": wind,
        "rain_in_hr": rain_total,
        "snow_in_hr": snow_val
    }


def _find_nearest_hour(times: list[str], target: datetime) -> int:
    best_idx = 0
    best_diff = float('inf')
    
    for i, t in enumerate(times):
        try:
            forecast_time = datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
            diff = abs((forecast_time - target).total_seconds())
            if diff < best_diff:
                best_diff = diff
                best_idx = i
        except ValueError:
            continue
    
    return best_idx


def build_checkpoint_heatmap_grid(checkpoints: list[dict], raw_weather: list[dict],
                                   departure: datetime, load_lb: float) -> list[list[Optional[int]]]:
    """
    Build a 48-hour risk grid for each checkpoint.
    Returns a list (per checkpoint) of 48 risk levels (0-4 or None if outside forecast).
    """
    from .risk import classify_checkpoint_risk
    
    departure_utc = departure.astimezone(timezone.utc) if departure.tzinfo else departure.replace(tzinfo=timezone.utc)
    
    grid = []
    
    for i, cp in enumerate(checkpoints):
        if i >= len(raw_weather):
            grid.append([None] * 48)
            continue
        
        cp_eta = cp.get("eta")
        if isinstance(cp_eta, str):
            cp_eta = datetime.fromisoformat(cp_eta)
        if cp_eta and cp_eta.tzinfo:
            cp_eta = cp_eta.astimezone(timezone.utc)
        
        if cp_eta:
            eta_offset_hours = (cp_eta - departure_utc).total_seconds() / 3600
        else:
            eta_offset_hours = cp["distance_miles"] / 50.0
        
        hourly_risks: list[Optional[int]] = []
        for hour_shift in range(48):
            target_time = departure_utc + timedelta(hours=hour_shift + eta_offset_hours)
            weather = _extract_weather_at_time(raw_weather[i], target_time)
            
            if weather["wind_mph"] is None:
                hourly_risks.append(None)
            else:
                risk_data = classify_checkpoint_risk(weather, load_lb)
                hourly_risks.append(risk_data["overall_risk"])
        
        grid.append(hourly_risks)
    
    return grid


def build_corridor_heatmap(routes: list[dict], departure: datetime, load_lb: float) -> dict:
    """
    Build corridor heatmap by sampling points along routes with perpendicular offsets.
    Returns risk levels per point per hour for the 48h window from departure.
    """
    from .risk import classify_checkpoint_risk
    
    now_utc = datetime.now(timezone.utc)
    departure_utc = departure.astimezone(timezone.utc) if departure.tzinfo else departure.replace(tzinfo=timezone.utc)
    
    corridor_points = []
    seen_coords = set()
    
    for route in routes:
        geometry = route.get("geometry", [])
        if not geometry:
            continue
        
        total_dist = route.get("distance_m", 0)
        if total_dist == 0:
            continue
        
        sample_interval = 25000
        num_samples = max(2, int(total_dist / sample_interval))
        
        for i in range(num_samples + 1):
            frac = i / num_samples
            idx = int(frac * (len(geometry) - 1))
            lat, lon = geometry[idx]
            
            offsets = [(0, 0), (0.12, 0), (-0.12, 0), (0, 0.12), (0, -0.12),
                       (0.08, 0.08), (-0.08, 0.08), (0.08, -0.08), (-0.08, -0.08)]
            for lat_off, lon_off in offsets:
                plat = round(lat + lat_off, 4)
                plon = round(lon + lon_off, 4)
                coord_key = (plat, plon)
                if coord_key not in seen_coords:
                    seen_coords.add(coord_key)
                    corridor_points.append({"lat": plat, "lon": plon})
    
    if len(corridor_points) > 150:
        step = len(corridor_points) // 150
        corridor_points = corridor_points[::step][:150]
    
    if not corridor_points:
        return {"points": [], "bounds": None}
    
    lead_hours = max(0, (departure_utc - now_utc).total_seconds() / 3600)
    forecast_hours = int(lead_hours + 50)
    forecast_hours = min(forecast_hours, 384)
    
    weather_data = _fetch_batch(corridor_points, forecast_hours=forecast_hours)
    
    result_points = []
    for i, point in enumerate(corridor_points):
        if i >= len(weather_data):
            break
        
        hourly_risks: list[Optional[int]] = []
        for hour_shift in range(48):
            target_time = departure_utc + timedelta(hours=hour_shift)
            weather = _extract_weather_at_time(weather_data[i], target_time)
            
            if weather["wind_mph"] is None:
                hourly_risks.append(None)
            else:
                risk_data = classify_checkpoint_risk(weather, load_lb)
                hourly_risks.append(risk_data["overall_risk"])
        
        result_points.append({
            "lat": point["lat"],
            "lon": point["lon"],
            "risk": hourly_risks
        })
    
    all_lats = [p["lat"] for p in corridor_points]
    all_lons = [p["lon"] for p in corridor_points]
    
    return {
        "points": result_points,
        "bounds": {
            "min_lat": min(all_lats),
            "max_lat": max(all_lats),
            "min_lon": min(all_lons),
            "max_lon": max(all_lons)
        }
    }
