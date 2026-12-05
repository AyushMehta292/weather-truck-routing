import pytest
from routes.risk import (
    classify_wind_risk, classify_rain_risk, classify_snow_risk,
    apply_load_rules, classify_checkpoint_risk,
    RISK_LOW, RISK_MODERATE, RISK_HIGH, RISK_SEVERE, RISK_NO_TRAVEL
)


class TestWindRisk:
    """Wind: <25 Low, [25,35) Mod, [35,45) High, [45,55) Severe, >=55 NoTravel"""
    
    def test_low_wind(self):
        assert classify_wind_risk(0) == RISK_LOW
        assert classify_wind_risk(10) == RISK_LOW
        assert classify_wind_risk(24.9) == RISK_LOW
    
    def test_exactly_25_is_moderate(self):
        assert classify_wind_risk(25) == RISK_MODERATE
    
    def test_moderate_wind(self):
        assert classify_wind_risk(30) == RISK_MODERATE
        assert classify_wind_risk(34.6) == RISK_MODERATE
        assert classify_wind_risk(34.9) == RISK_MODERATE
    
    def test_exactly_35_is_high(self):
        assert classify_wind_risk(35) == RISK_HIGH
    
    def test_high_wind(self):
        assert classify_wind_risk(40) == RISK_HIGH
        assert classify_wind_risk(44.9) == RISK_HIGH
    
    def test_exactly_45_is_severe(self):
        assert classify_wind_risk(45) == RISK_SEVERE
    
    def test_severe_wind(self):
        assert classify_wind_risk(50) == RISK_SEVERE
        assert classify_wind_risk(54.9) == RISK_SEVERE
    
    def test_exactly_55_is_no_travel(self):
        assert classify_wind_risk(55) == RISK_NO_TRAVEL
    
    def test_extreme_wind(self):
        assert classify_wind_risk(70) == RISK_NO_TRAVEL


class TestRainRisk:
    """Rain: <0.10 Low, [0.10,0.25] Mod, (0.25,0.50] High, (0.50,1.00] Severe, >1.00 NoTravel"""
    
    def test_low_rain(self):
        assert classify_rain_risk(0) == RISK_LOW
        assert classify_rain_risk(0.05) == RISK_LOW
        assert classify_rain_risk(0.09) == RISK_LOW
    
    def test_exactly_010_is_moderate(self):
        assert classify_rain_risk(0.10) == RISK_MODERATE
    
    def test_exactly_025_is_moderate(self):
        # upper bound inclusive for moderate band
        assert classify_rain_risk(0.25) == RISK_MODERATE
    
    def test_just_above_025_is_high(self):
        assert classify_rain_risk(0.251) == RISK_HIGH
    
    def test_high_rain(self):
        assert classify_rain_risk(0.30) == RISK_HIGH
        assert classify_rain_risk(0.49) == RISK_HIGH
    
    def test_exactly_050_is_high(self):
        # upper bound inclusive for high band
        assert classify_rain_risk(0.50) == RISK_HIGH
    
    def test_just_above_050_is_severe(self):
        assert classify_rain_risk(0.501) == RISK_SEVERE
    
    def test_severe_rain(self):
        assert classify_rain_risk(0.75) == RISK_SEVERE
    
    def test_exactly_100_is_severe(self):
        # upper bound inclusive for severe band
        assert classify_rain_risk(1.00) == RISK_SEVERE
    
    def test_just_above_100_is_no_travel(self):
        assert classify_rain_risk(1.01) == RISK_NO_TRAVEL
    
    def test_heavy_rain(self):
        assert classify_rain_risk(2.0) == RISK_NO_TRAVEL


class TestSnowRisk:
    """Snow: <0.5 Low, [0.5,1.0] Mod, (1.0,2.0] High, (2.0,3.0] Severe, >3.0 NoTravel"""
    
    def test_low_snow(self):
        assert classify_snow_risk(0) == RISK_LOW
        assert classify_snow_risk(0.3) == RISK_LOW
        assert classify_snow_risk(0.49) == RISK_LOW
    
    def test_exactly_05_is_moderate(self):
        assert classify_snow_risk(0.5) == RISK_MODERATE
    
    def test_exactly_10_is_moderate(self):
        # upper bound inclusive for moderate band
        assert classify_snow_risk(1.0) == RISK_MODERATE
    
    def test_just_above_10_is_high(self):
        assert classify_snow_risk(1.01) == RISK_HIGH
    
    def test_high_snow(self):
        assert classify_snow_risk(1.5) == RISK_HIGH
    
    def test_exactly_20_is_high(self):
        # upper bound inclusive for high band
        assert classify_snow_risk(2.0) == RISK_HIGH
    
    def test_just_above_20_is_severe(self):
        assert classify_snow_risk(2.01) == RISK_SEVERE
    
    def test_severe_snow(self):
        assert classify_snow_risk(2.5) == RISK_SEVERE
    
    def test_exactly_30_is_severe(self):
        # upper bound inclusive for severe band
        assert classify_snow_risk(3.0) == RISK_SEVERE
    
    def test_just_above_30_is_no_travel(self):
        assert classify_snow_risk(3.01) == RISK_NO_TRAVEL
    
    def test_heavy_snow(self):
        assert classify_snow_risk(5.0) == RISK_NO_TRAVEL


class TestLoadRules:
    """Load rules use strict ">": exactly at threshold stays at base level."""
    
    def test_55mph_always_no_travel(self):
        assert apply_load_rules(55, 10000, RISK_LOW) == RISK_NO_TRAVEL
        assert apply_load_rules(55, 50000, RISK_LOW) == RISK_NO_TRAVEL
        assert apply_load_rules(60, 0, RISK_HIGH) == RISK_NO_TRAVEL
    
    def test_45_54_over_30k_is_no_travel(self):
        assert apply_load_rules(45, 30001, RISK_LOW) == RISK_NO_TRAVEL
        assert apply_load_rules(50, 35000, RISK_MODERATE) == RISK_NO_TRAVEL
        assert apply_load_rules(54, 40000, RISK_HIGH) == RISK_NO_TRAVEL
    
    def test_45_54_exactly_30k_stays_base(self):
        # strict > means exactly 30000 doesn't trigger
        assert apply_load_rules(45, 30000, RISK_LOW) == RISK_LOW
        assert apply_load_rules(50, 30000, RISK_SEVERE) == RISK_SEVERE
    
    def test_35_44_over_40k_raises_to_severe(self):
        assert apply_load_rules(35, 40001, RISK_LOW) == RISK_SEVERE
        assert apply_load_rules(40, 50000, RISK_MODERATE) == RISK_SEVERE
        assert apply_load_rules(44, 45000, RISK_HIGH) == RISK_SEVERE
    
    def test_35_44_exactly_40k_stays_base(self):
        # strict > means exactly 40000 doesn't trigger
        assert apply_load_rules(35, 40000, RISK_LOW) == RISK_LOW
        assert apply_load_rules(40, 40000, RISK_HIGH) == RISK_HIGH
    
    def test_load_never_downgrades(self):
        # if base is already NoTravel (from rain/snow), load rule shouldn't change it
        assert apply_load_rules(40, 45000, RISK_NO_TRAVEL) == RISK_NO_TRAVEL
        assert apply_load_rules(50, 35000, RISK_NO_TRAVEL) == RISK_NO_TRAVEL
    
    def test_under_35mph_ignores_load(self):
        assert apply_load_rules(34, 50000, RISK_LOW) == RISK_LOW
        assert apply_load_rules(25, 100000, RISK_MODERATE) == RISK_MODERATE


class TestCheckpointRisk:
    def test_overall_is_worst_of_three(self):
        result = classify_checkpoint_risk(
            {"wind_mph": 10, "rain_in_hr": 0.60, "snow_in_hr": 0},
            load_lb=20000
        )
        assert result["overall_risk"] == RISK_SEVERE
        assert result["wind_risk"] == RISK_LOW
        assert result["rain_risk"] == RISK_SEVERE
    
    def test_load_rule_applied_on_top(self):
        # 50 mph wind is Severe, but with >30k load becomes NoTravel
        result = classify_checkpoint_risk(
            {"wind_mph": 50, "rain_in_hr": 0, "snow_in_hr": 0},
            load_lb=35000
        )
        assert result["overall_risk"] == RISK_NO_TRAVEL
    
    def test_load_cannot_override_no_travel_from_weather(self):
        # heavy rain causes NoTravel, load rule at 40mph shouldn't change it
        result = classify_checkpoint_risk(
            {"wind_mph": 40, "rain_in_hr": 1.5, "snow_in_hr": 0},
            load_lb=45000
        )
        assert result["overall_risk"] == RISK_NO_TRAVEL
        assert result["rain_risk"] == RISK_NO_TRAVEL
    
    def test_all_low(self):
        result = classify_checkpoint_risk(
            {"wind_mph": 10, "rain_in_hr": 0.05, "snow_in_hr": 0.2},
            load_lb=20000
        )
        assert result["overall_risk"] == RISK_LOW
        assert result["risk_name"] == "Low"
