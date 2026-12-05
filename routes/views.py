import json
from datetime import datetime, timedelta, timezone

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt

from .geocoding import geocode
from .routing import get_routes
from .checkpoints import sample_checkpoints
from .weather import fetch_weather_for_checkpoints, fetch_corridor_weather, build_checkpoint_heatmap_grid
from .risk import classify_checkpoint_risk
from .recommendation import compute_route_summary, recommend_route


@csrf_exempt
@require_http_methods(["POST"])
def calculate_routes(request):
    """
    Main endpoint for route calculation.
    
    POST body:
    {
        "origin": "Chicago, IL",
        "destination": "Denver, CO",
        "departure": "2024-01-15T08:00:00-06:00",
        "load_lb": 35000,
        "checkpoint_interval_miles": 25
    }
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    
    origin_text = data.get("origin")
    dest_text = data.get("destination")
    departure_str = data.get("departure")
    load_lb = data.get("load_lb", 0)
    interval = data.get("checkpoint_interval_miles", 25)
    
    if not origin_text or not dest_text:
        return JsonResponse({"error": "origin and destination required"}, status=400)
    
    if interval not in [10, 25, 50]:
        return JsonResponse({"error": "checkpoint_interval_miles must be 10, 25, or 50"}, status=400)
    
    try:
        departure = datetime.fromisoformat(departure_str)
    except (TypeError, ValueError):
        return JsonResponse({"error": "Invalid departure datetime format"}, status=400)
    
    # make departure timezone-aware if it isn't
    if departure.tzinfo is None:
        departure = departure.replace(tzinfo=timezone.utc)
    
    now = datetime.now(timezone.utc)
    
    # reject departures more than 1 hour in the past
    if departure < now - timedelta(hours=1):
        return JsonResponse({"error": "Departure time is in the past"}, status=400)
    
    # reject departures more than 48 hours out (weather forecast limit)
    if departure > now + timedelta(hours=48):
        return JsonResponse({
            "error": "Departure more than 48 hours in the future - weather forecast not available"
        }, status=400)
    
    # geocode locations
    origin_coords = geocode(origin_text)
    dest_coords = geocode(dest_text)
    
    if not origin_coords:
        return JsonResponse({"error": f"Could not geocode origin: {origin_text}"}, status=400)
    if not dest_coords:
        return JsonResponse({"error": f"Could not geocode destination: {dest_text}"}, status=400)
    
    # get routes
    routes, alternatives_info = get_routes(origin_coords, dest_coords)
    if not routes:
        return JsonResponse({"error": "No routes found"}, status=400)
    
    # process each route
    route_results = []
    
    for route in routes:
        checkpoints = sample_checkpoints(route, interval, departure)
        checkpoints, raw_weather = fetch_weather_for_checkpoints(checkpoints, departure)
        
        for cp in checkpoints:
            cp["risk"] = classify_checkpoint_risk(cp.get("weather", {}), load_lb)
            cp["eta"] = cp["eta"].isoformat()
        
        summary = compute_route_summary(route, checkpoints, load_lb)
        
        # build 48-hour risk grid for heatmap slider
        heatmap_grid = build_checkpoint_heatmap_grid(checkpoints, raw_weather, departure, load_lb)
        
        route_results.append({
            "index": route["index"],
            "summary": summary,
            "checkpoints": checkpoints,
            "geometry": route["geometry"],
            "heatmap_grid": heatmap_grid
        })
    
    # get recommendation
    summaries = [r["summary"] for r in route_results]
    recommendation = recommend_route(summaries)
    
    # get corridor heatmap data
    heatmap = fetch_corridor_weather(routes, departure)
    
    return JsonResponse({
        "origin": {"text": origin_text, "coords": origin_coords},
        "destination": {"text": dest_text, "coords": dest_coords},
        "departure": departure.isoformat(),
        "load_lb": load_lb,
        "checkpoint_interval_miles": interval,
        "routes": route_results,
        "alternatives_info": alternatives_info,
        "recommendation": recommendation,
        "heatmap": heatmap
    })


@require_http_methods(["GET"])
def health(request):
    return JsonResponse({"status": "ok"})
