import requests
import polyline

OSRM_URL = "https://router.project-osrm.org/route/v1/driving"


class NoRouteError(Exception):
    """Raised when OSRM cannot find a route between the given points."""
    pass


def get_routes(origin: tuple[float, float], dest: tuple[float, float]) -> tuple[list[dict], dict]:
    """
    Fetch up to 3 route alternatives from OSRM.
    
    Returns (routes, alternatives_info) where alternatives_info explains
    how many real alternatives were returned and why any are fallbacks.
    
    Raises NoRouteError if OSRM returns code NoRoute.
    """
    coord_str = f"{origin[1]},{origin[0]};{dest[1]},{dest[0]}"
    
    resp = requests.get(
        f"{OSRM_URL}/{coord_str}",
        params={
            "alternatives": "true",
            "overview": "full",
            "geometries": "polyline",
            "steps": "true"
        },
        timeout=30
    )
    
    data = resp.json()
    code = data.get("code")
    
    if code == "NoRoute":
        raise NoRouteError("No driving route found between these locations")
    
    resp.raise_for_status()
    
    if code != "Ok":
        raise ValueError(f"OSRM error: {data.get('message', 'unknown')}")
    
    routes = []
    for i, route in enumerate(data.get("routes", [])):
        routes.append(_parse_route(route, i))
    
    osrm_count = len(routes)
    
    alternatives_info = {
        "osrm_alternatives": osrm_count,
        "total_routes": osrm_count,
        "fallback_routes": 0,
        "fallback_reason": None
    }
    
    if osrm_count < 3 and routes:
        detours = _generate_detours(origin, dest, osrm_count)
        for detour in detours:
            if len(routes) >= 3:
                break
            routes.append(detour)
        
        fallback_count = len(routes) - osrm_count
        if fallback_count > 0:
            alternatives_info["total_routes"] = len(routes)
            alternatives_info["fallback_routes"] = fallback_count
            alternatives_info["fallback_reason"] = (
                f"OSRM returned {osrm_count} alternative(s); "
                f"{fallback_count} detour route(s) added via midpoint offset"
            )
    
    return routes[:3], alternatives_info


def _parse_route(route: dict, index: int) -> dict:
    coords = polyline.decode(route["geometry"])
    
    leg_data = []
    cumulative_dist = 0
    cumulative_time = 0
    
    for leg in route.get("legs", []):
        for step in leg.get("steps", []):
            step_dist = step.get("distance", 0)
            step_duration = step.get("duration", 0)
            step_coords = polyline.decode(step.get("geometry", ""))
            
            if step_coords:
                leg_data.append({
                    "start_dist": cumulative_dist,
                    "end_dist": cumulative_dist + step_dist,
                    "start_time": cumulative_time,
                    "end_time": cumulative_time + step_duration,
                    "coords": step_coords
                })
            
            cumulative_dist += step_dist
            cumulative_time += step_duration
    
    return {
        "index": index,
        "distance_m": route.get("distance", 0),
        "duration_s": route.get("duration", 0),
        "geometry": coords,
        "steps": leg_data,
        "is_detour": False
    }


def _generate_detours(origin: tuple, dest: tuple, existing_count: int) -> list[dict]:
    """
    Generate detour routes by adding a via-point offset from the direct line.
    """
    detours = []
    
    mid_lat = (origin[0] + dest[0]) / 2
    mid_lon = (origin[1] + dest[1]) / 2
    
    offsets = [(0.3, 0), (-0.3, 0)]
    
    for i, (lat_off, lon_off) in enumerate(offsets):
        if existing_count + len(detours) >= 3:
            break
            
        via_lat = mid_lat + lat_off
        via_lon = mid_lon + lon_off
        
        coord_str = f"{origin[1]},{origin[0]};{via_lon},{via_lat};{dest[1]},{dest[0]}"
        
        try:
            resp = requests.get(
                f"{OSRM_URL}/{coord_str}",
                params={
                    "overview": "full",
                    "geometries": "polyline",
                    "steps": "true"
                },
                timeout=30
            )
            resp.raise_for_status()
            data = resp.json()
            
            if data.get("code") == "Ok" and data.get("routes"):
                route = _parse_route(data["routes"][0], existing_count + len(detours))
                route["is_detour"] = True
                route["detour_direction"] = "north" if lat_off > 0 else "south"
                detours.append(route)
        except Exception:
            continue
    
    return detours
