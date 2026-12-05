import math
from datetime import datetime, timedelta

METERS_PER_MILE = 1609.34


def sample_checkpoints(route: dict, interval_miles: int, departure: datetime) -> list[dict]:
    """
    Sample points along the route at the given mile interval.
    
    Uses the route's step-by-step duration data to compute accurate ETAs
    rather than assuming constant speed.
    """
    interval_m = interval_miles * METERS_PER_MILE
    coords = route["geometry"]
    steps = route["steps"]
    total_dist = route["distance_m"]
    
    checkpoints = []
    
    # always include origin
    checkpoints.append({
        "lat": coords[0][0],
        "lon": coords[0][1],
        "distance_miles": 0,
        "eta": departure
    })
    
    current_dist = interval_m
    while current_dist < total_dist:
        point = _interpolate_point_at_distance(coords, current_dist)
        eta = _get_eta_at_distance(steps, current_dist, departure, total_dist, route["duration_s"])
        
        checkpoints.append({
            "lat": point[0],
            "lon": point[1],
            "distance_miles": current_dist / METERS_PER_MILE,
            "eta": eta
        })
        current_dist += interval_m
    
    # always include destination
    if coords:
        end_eta = departure + timedelta(seconds=route["duration_s"])
        checkpoints.append({
            "lat": coords[-1][0],
            "lon": coords[-1][1],
            "distance_miles": total_dist / METERS_PER_MILE,
            "eta": end_eta
        })
    
    return checkpoints


def _interpolate_point_at_distance(coords: list, target_dist: float) -> tuple[float, float]:
    """Find the point along the polyline at the given cumulative distance."""
    traveled = 0
    
    for i in range(len(coords) - 1):
        segment_dist = _haversine_m(coords[i], coords[i + 1])
        
        if traveled + segment_dist >= target_dist:
            # interpolate within this segment
            remaining = target_dist - traveled
            ratio = remaining / segment_dist if segment_dist > 0 else 0
            
            lat = coords[i][0] + ratio * (coords[i + 1][0] - coords[i][0])
            lon = coords[i][1] + ratio * (coords[i + 1][1] - coords[i][1])
            return (lat, lon)
        
        traveled += segment_dist
    
    return coords[-1] if coords else (0, 0)


def _get_eta_at_distance(steps: list, dist_m: float, departure: datetime,
                         total_dist: float, total_duration: float) -> datetime:
    """
    Calculate ETA using step-by-step timing data.
    Falls back to linear interpolation if step data is unavailable.
    """
    if not steps:
        # fallback: assume constant speed
        if total_dist > 0:
            ratio = dist_m / total_dist
            elapsed = ratio * total_duration
        else:
            elapsed = 0
        return departure + timedelta(seconds=elapsed)
    
    # find the step containing this distance and interpolate
    for step in steps:
        if step["start_dist"] <= dist_m <= step["end_dist"]:
            step_len = step["end_dist"] - step["start_dist"]
            if step_len > 0:
                ratio = (dist_m - step["start_dist"]) / step_len
                elapsed = step["start_time"] + ratio * (step["end_time"] - step["start_time"])
            else:
                elapsed = step["start_time"]
            return departure + timedelta(seconds=elapsed)
    
    # past all steps, use total duration
    return departure + timedelta(seconds=total_duration)


def _haversine_m(p1: tuple, p2: tuple) -> float:
    """Distance in meters between two (lat, lon) points."""
    R = 6371000  # earth radius in meters
    lat1, lon1 = math.radians(p1[0]), math.radians(p1[1])
    lat2, lon2 = math.radians(p2[0]), math.radians(p2[1])
    
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    
    return R * c
