import json
import math
from datetime import datetime, timedelta, timezone

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from requests.exceptions import RequestException

from .geocoding import geocode
from .routing import get_routes, NoRouteError
from .checkpoints import sample_checkpoints
from .weather import fetch_weather_for_checkpoints, build_checkpoint_heatmap_grid, build_corridor_heatmap
from .risk import classify_checkpoint_risk
from .recommendation import compute_route_summary, recommend_route


@csrf_exempt
@require_http_methods(["POST"])
def calculate_routes(request):
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    
    if not isinstance(data, dict):
        return JsonResponse({"error": "JSON object required"}, status=400)
    
    origin_text = data.get("origin")
    dest_text = data.get("destination")
    departure_str = data.get("departure")
    load_lb_raw = data.get("load_lb", 0)
    interval = data.get("checkpoint_interval_miles", 25)
    
    if not origin_text or not dest_text:
        return JsonResponse({"error": "origin and destination required"}, status=400)
    
    if interval not in [10, 25, 50]:
        return JsonResponse({"error": "checkpoint_interval_miles must be 10, 25, or 50"}, status=400)
    
    try:
        load_lb = float(load_lb_raw)
    except (TypeError, ValueError):
        return JsonResponse({"error": "load_lb must be a number"}, status=400)
    
    if not math.isfinite(load_lb):
        return JsonResponse({"error": "load_lb must be a finite number"}, status=400)
    
    if load_lb < 0 or load_lb > 200000:
        return JsonResponse({"error": "load_lb must be between 0 and 200000"}, status=400)
    
    try:
        departure = datetime.fromisoformat(departure_str)
    except (TypeError, ValueError):
        return JsonResponse({"error": "Invalid departure datetime format"}, status=400)
    
    if departure.tzinfo is None:
        departure = departure.replace(tzinfo=timezone.utc)
    
    departure_utc = departure.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    
    if departure_utc < now - timedelta(hours=1):
        return JsonResponse({"error": "Departure time is in the past"}, status=400)
    
    if departure_utc > now + timedelta(hours=48):
        return JsonResponse({
            "error": "Departure more than 48 hours in the future - weather forecast not available"
        }, status=400)
    
    try:
        origin_coords = geocode(origin_text)
        dest_coords = geocode(dest_text)
    except RequestException:
        return JsonResponse({"error": "Geocoding service unavailable"}, status=502)
    
    if not origin_coords:
        return JsonResponse({"error": f"Could not geocode origin: {origin_text}"}, status=400)
    if not dest_coords:
        return JsonResponse({"error": f"Could not geocode destination: {dest_text}"}, status=400)
    
    try:
        routes, alternatives_info = get_routes(origin_coords, dest_coords)
    except NoRouteError as e:
        return JsonResponse({"error": str(e)}, status=422)
    except RequestException:
        return JsonResponse({"error": "Routing service unavailable"}, status=502)
    
    if not routes:
        return JsonResponse({"error": "No routes found"}, status=400)
    
    try:
        route_results = []
        
        for route in routes:
            checkpoints = sample_checkpoints(route, interval, departure_utc)
            checkpoints, raw_weather = fetch_weather_for_checkpoints(checkpoints, departure_utc)
            
            for cp in checkpoints:
                weather = cp.get("weather", {})
                if weather.get("wind_mph") is None:
                    weather = {"wind_mph": 0, "rain_in_hr": 0, "snow_in_hr": 0}
                    cp["weather"] = weather
                cp["risk"] = classify_checkpoint_risk(weather, load_lb)
                if isinstance(cp["eta"], datetime):
                    cp["eta"] = cp["eta"].replace(microsecond=0).isoformat()
            
            summary = compute_route_summary(route, checkpoints)
            heatmap_grid = build_checkpoint_heatmap_grid(checkpoints, raw_weather, departure_utc, load_lb)
            
            geometry = [(round(lat, 5), round(lon, 5)) for lat, lon in route["geometry"]]
            
            route_results.append({
                "index": route["index"],
                "summary": summary,
                "checkpoints": checkpoints,
                "geometry": geometry,
                "heatmap_grid": heatmap_grid
            })
        
        summaries = [r["summary"] for r in route_results]
        recommendation = recommend_route(summaries)
        
        corridor = build_corridor_heatmap(routes, departure_utc, load_lb)
    except RequestException:
        return JsonResponse({"error": "Weather service unavailable"}, status=502)
    
    return JsonResponse({
        "origin": {"text": origin_text, "coords": origin_coords},
        "destination": {"text": dest_text, "coords": dest_coords},
        "departure": departure_utc.replace(microsecond=0).isoformat(),
        "load_lb": load_lb,
        "checkpoint_interval_miles": interval,
        "routes": route_results,
        "alternatives_info": alternatives_info,
        "recommendation": recommendation,
        "corridor": corridor
    })


@require_http_methods(["GET"])
def health(request):
    return JsonResponse({"status": "ok"})
