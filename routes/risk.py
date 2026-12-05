"""
Risk classification per the assessment spec.

Wind: continuous ranges with lower-bound inclusive.
  <25 Low, [25,35) Moderate, [35,45) High, [45,55) Severe, >=55 NoTravel

Rain/Snow: bands include their UPPER edge (since NoTravel is strictly ">").
  Rain: <0.10 Low, [0.10,0.25] Mod, (0.25,0.50] High, (0.50,1.00] Severe, >1.00 NoTravel
  Snow: <0.5 Low, [0.5,1.0] Mod, (1.0,2.0] High, (2.0,3.0] Severe, >3.0 NoTravel

Load rules use strict ">": 30k at 45-54 stays Severe, 40k at 35-44 stays High.
Load only ever raises risk via max(), never overwrites.
"""

RISK_LOW = 0
RISK_MODERATE = 1
RISK_HIGH = 2
RISK_SEVERE = 3
RISK_NO_TRAVEL = 4

RISK_NAMES = ["Low", "Moderate", "High", "Severe", "NoTravel"]


def classify_wind_risk(wind_mph: float) -> int:
    """Wind: <25 Low, [25,35) Mod, [35,45) High, [45,55) Severe, >=55 NoTravel"""
    if wind_mph >= 55:
        return RISK_NO_TRAVEL
    if wind_mph >= 45:
        return RISK_SEVERE
    if wind_mph >= 35:
        return RISK_HIGH
    if wind_mph >= 25:
        return RISK_MODERATE
    return RISK_LOW


def classify_rain_risk(rain_in_hr: float) -> int:
    """Rain: <0.10 Low, [0.10,0.25] Mod, (0.25,0.50] High, (0.50,1.00] Severe, >1.00 NoTravel"""
    if rain_in_hr > 1.0:
        return RISK_NO_TRAVEL
    if rain_in_hr > 0.50:
        return RISK_SEVERE
    if rain_in_hr > 0.25:
        return RISK_HIGH
    if rain_in_hr >= 0.10:
        return RISK_MODERATE
    return RISK_LOW


def classify_snow_risk(snow_in_hr: float) -> int:
    """Snow: <0.5 Low, [0.5,1.0] Mod, (1.0,2.0] High, (2.0,3.0] Severe, >3.0 NoTravel"""
    if snow_in_hr > 3.0:
        return RISK_NO_TRAVEL
    if snow_in_hr > 2.0:
        return RISK_SEVERE
    if snow_in_hr > 1.0:
        return RISK_HIGH
    if snow_in_hr >= 0.5:
        return RISK_MODERATE
    return RISK_LOW


def apply_load_rules(wind_mph: float, load_lb: float, base_risk: int) -> int:
    """
    Load adjustments (strict ">" for weight thresholds):
    - >=55 mph → NoTravel for any load
    - [45,55) mph + >30,000 lb → NoTravel
    - [35,45) mph + >40,000 lb → Severe (via max, never downgrades)
    """
    if wind_mph >= 55:
        return max(base_risk, RISK_NO_TRAVEL)
    
    if 45 <= wind_mph < 55 and load_lb > 30000:
        return max(base_risk, RISK_NO_TRAVEL)
    
    if 35 <= wind_mph < 45 and load_lb > 40000:
        return max(base_risk, RISK_SEVERE)
    
    return base_risk


def classify_checkpoint_risk(weather: dict, load_lb: float) -> dict:
    """
    Classify risk at a checkpoint: worst of wind/rain/snow, then apply load rules.
    Load rules can only raise the level, never lower it.
    """
    wind = weather.get("wind_mph", 0)
    rain = weather.get("rain_in_hr", 0)
    snow = weather.get("snow_in_hr", 0)
    
    wind_risk = classify_wind_risk(wind)
    rain_risk = classify_rain_risk(rain)
    snow_risk = classify_snow_risk(snow)
    
    overall = max(wind_risk, rain_risk, snow_risk)
    overall = apply_load_rules(wind, load_lb, overall)
    
    return {
        "wind_risk": wind_risk,
        "rain_risk": rain_risk,
        "snow_risk": snow_risk,
        "overall_risk": overall,
        "risk_name": RISK_NAMES[overall]
    }
