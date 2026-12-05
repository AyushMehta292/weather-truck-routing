from .risk import RISK_NAMES, RISK_LOW, RISK_NO_TRAVEL


def compute_route_summary(route: dict, checkpoints: list[dict], load_lb: float) -> dict:
    """
    Compute risk statistics for a route based on its checkpoints.
    
    Miles per checkpoint = distance it covers (half the gap to each neighbor,
    endpoints clipped to the route bounds).
    """
    total_miles = route["distance_m"] / 1609.34
    miles_by_risk = {name: 0.0 for name in RISK_NAMES}
    weighted_risk = 0.0
    worst_risk = RISK_LOW
    risk_reasons = []
    
    n = len(checkpoints)
    for i, cp in enumerate(checkpoints):
        risk_level = cp.get("risk", {}).get("overall_risk", RISK_LOW)
        
        # each checkpoint covers half the distance to its neighbors
        if i == 0:
            if n > 1:
                segment = (checkpoints[1]["distance_miles"] - cp["distance_miles"]) / 2
            else:
                segment = 0
        elif i == n - 1:
            segment = (cp["distance_miles"] - checkpoints[i-1]["distance_miles"]) / 2
        else:
            prev_dist = checkpoints[i-1]["distance_miles"]
            next_dist = checkpoints[i+1]["distance_miles"]
            segment = (next_dist - prev_dist) / 2
        
        segment = max(0, segment)
        miles_by_risk[RISK_NAMES[risk_level]] += segment
        weighted_risk += risk_level * segment
        worst_risk = max(worst_risk, risk_level)
        
        if risk_level >= 2:  # High or worse
            weather = cp.get("weather", {})
            risk_reasons.append({
                "mile": round(cp["distance_miles"], 1),
                "level": RISK_NAMES[risk_level],
                "wind_mph": round(weather.get("wind_mph", 0), 1),
                "rain_in_hr": round(weather.get("rain_in_hr", 0), 3),
                "snow_in_hr": round(weather.get("snow_in_hr", 0), 3)
            })
    
    avg_risk = weighted_risk / total_miles if total_miles > 0 else 0
    
    return {
        "route_index": route["index"],
        "distance_miles": round(total_miles, 1),
        "duration_hours": round(route["duration_s"] / 3600, 2),
        "is_detour": route.get("is_detour", False),
        "detour_direction": route.get("detour_direction"),
        "miles_by_risk": {k: round(v, 1) for k, v in miles_by_risk.items()},
        "avg_risk": round(avg_risk, 3),
        "worst_risk": RISK_NAMES[worst_risk],
        "risk_reasons": risk_reasons[:5]
    }


def recommend_route(summaries: list[dict]) -> dict:
    """
    Pick the best route using strict sort key ordering:
    1. has_no_travel (bool) - routes with any NoTravel miles rank last
    2. severe_miles
    3. high_miles
    4. avg_risk
    5. duration_hours
    """
    def sort_key(s):
        has_no_travel = s["miles_by_risk"]["NoTravel"] > 0
        return (
            has_no_travel,
            s["miles_by_risk"]["Severe"],
            s["miles_by_risk"]["High"],
            s["avg_risk"],
            s["duration_hours"]
        )
    
    ranked = sorted(summaries, key=sort_key)
    best = ranked[0]
    
    reasons = []
    has_no_travel = best["miles_by_risk"]["NoTravel"] > 0
    
    if has_no_travel:
        reasons.append("WARNING: All routes have NoTravel conditions - travel not recommended")
        reasons.append(f"This route has the fewest NoTravel miles ({best['miles_by_risk']['NoTravel']})")
    elif len(ranked) > 1:
        runner_up = ranked[1]
        
        if runner_up["miles_by_risk"]["NoTravel"] > 0:
            reasons.append("Only route without NoTravel conditions")
        elif best["miles_by_risk"]["Severe"] < runner_up["miles_by_risk"]["Severe"]:
            reasons.append(f"Fewest Severe miles ({best['miles_by_risk']['Severe']} vs {runner_up['miles_by_risk']['Severe']})")
        elif best["miles_by_risk"]["High"] < runner_up["miles_by_risk"]["High"]:
            reasons.append(f"Fewest High-risk miles ({best['miles_by_risk']['High']} vs {runner_up['miles_by_risk']['High']})")
        elif best["avg_risk"] < runner_up["avg_risk"]:
            reasons.append(f"Lower average risk ({best['avg_risk']} vs {runner_up['avg_risk']})")
        elif best["duration_hours"] < runner_up["duration_hours"]:
            reasons.append(f"Shortest travel time ({best['duration_hours']}h)")
        else:
            reasons.append("Best overall balance of safety and time")
    else:
        reasons.append("Only viable route")
    
    return {
        "recommended_index": best["route_index"],
        "has_no_travel_warning": has_no_travel,
        "reasons": reasons,
        "all_summaries": ranked
    }
