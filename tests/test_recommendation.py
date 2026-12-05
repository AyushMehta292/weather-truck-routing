import pytest
from routes.recommendation import compute_route_summary, recommend_route
from routes.risk import RISK_LOW, RISK_MODERATE, RISK_HIGH, RISK_SEVERE, RISK_NO_TRAVEL


def make_checkpoint(distance_miles, risk_level):
    return {
        "distance_miles": distance_miles,
        "risk": {"overall_risk": risk_level},
        "weather": {"wind_mph": 0, "rain_in_hr": 0, "snow_in_hr": 0}
    }


def make_route(index, distance_m, duration_s, is_detour=False):
    return {
        "index": index,
        "distance_m": distance_m,
        "duration_s": duration_s,
        "is_detour": is_detour
    }


class TestMilesAttribution:
    """Miles per checkpoint = half the gap to each neighbor, clipped at endpoints."""
    
    def test_three_evenly_spaced_checkpoints(self):
        # 100 mile route, checkpoints at 0, 50, 100
        # cp0 covers 0-25 (25 mi), cp1 covers 25-75 (50 mi), cp2 covers 75-100 (25 mi)
        route = make_route(0, 100 * 1609.34, 7200)
        checkpoints = [
            make_checkpoint(0, RISK_LOW),
            make_checkpoint(50, RISK_HIGH),
            make_checkpoint(100, RISK_LOW)
        ]
        
        summary = compute_route_summary(route, checkpoints)
        
        assert summary["miles_by_risk"]["Low"] == pytest.approx(50, rel=0.1)
        assert summary["miles_by_risk"]["High"] == pytest.approx(50, rel=0.1)
    
    def test_four_checkpoints(self):
        # 100 mile route, checkpoints at 0, 25, 50, 100
        # cp0: 0-12.5 (12.5), cp1: 12.5-37.5 (25), cp2: 37.5-75 (37.5), cp3: 75-100 (25)
        route = make_route(0, 100 * 1609.34, 7200)
        checkpoints = [
            make_checkpoint(0, RISK_LOW),      # 12.5 mi
            make_checkpoint(25, RISK_LOW),     # 25 mi
            make_checkpoint(50, RISK_HIGH),    # 37.5 mi
            make_checkpoint(100, RISK_SEVERE)  # 25 mi
        ]
        
        summary = compute_route_summary(route, checkpoints)
        
        assert summary["miles_by_risk"]["Low"] == pytest.approx(37.5, rel=0.1)
        assert summary["miles_by_risk"]["High"] == pytest.approx(37.5, rel=0.1)
        assert summary["miles_by_risk"]["Severe"] == pytest.approx(25, rel=0.1)
    
    def test_single_checkpoint(self):
        # edge case: only start point
        route = make_route(0, 10 * 1609.34, 600)
        checkpoints = [make_checkpoint(0, RISK_LOW)]
        
        summary = compute_route_summary(route, checkpoints)
        # single checkpoint covers 0 miles (no neighbors)
        assert summary["miles_by_risk"]["Low"] == 0


class TestRecommendation:
    def test_prefers_fewer_severe_miles(self):
        summaries = [
            {
                "route_index": 0,
                "miles_by_risk": {"Low": 80, "Moderate": 0, "High": 0, "Severe": 20, "NoTravel": 0},
                "avg_risk": 0.6,
                "duration_hours": 2.0
            },
            {
                "route_index": 1,
                "miles_by_risk": {"Low": 90, "Moderate": 0, "High": 0, "Severe": 10, "NoTravel": 0},
                "avg_risk": 0.7,
                "duration_hours": 2.5
            }
        ]
        
        result = recommend_route(summaries)
        assert result["recommended_index"] == 1
    
    def test_prefers_fewer_high_when_severe_equal(self):
        summaries = [
            {
                "route_index": 0,
                "miles_by_risk": {"Low": 50, "Moderate": 0, "High": 40, "Severe": 10, "NoTravel": 0},
                "avg_risk": 1.0,
                "duration_hours": 2.0
            },
            {
                "route_index": 1,
                "miles_by_risk": {"Low": 70, "Moderate": 0, "High": 20, "Severe": 10, "NoTravel": 0},
                "avg_risk": 1.1,
                "duration_hours": 2.5
            }
        ]
        
        result = recommend_route(summaries)
        assert result["recommended_index"] == 1
    
    def test_prefers_lower_avg_when_high_equal(self):
        summaries = [
            {
                "route_index": 0,
                "miles_by_risk": {"Low": 80, "Moderate": 0, "High": 20, "Severe": 0, "NoTravel": 0},
                "avg_risk": 0.8,
                "duration_hours": 3.0
            },
            {
                "route_index": 1,
                "miles_by_risk": {"Low": 80, "Moderate": 0, "High": 20, "Severe": 0, "NoTravel": 0},
                "avg_risk": 0.5,
                "duration_hours": 2.0
            }
        ]
        
        result = recommend_route(summaries)
        assert result["recommended_index"] == 1
    
    def test_prefers_shorter_time_as_tiebreaker(self):
        summaries = [
            {
                "route_index": 0,
                "miles_by_risk": {"Low": 100, "Moderate": 0, "High": 0, "Severe": 0, "NoTravel": 0},
                "avg_risk": 0.0,
                "duration_hours": 3.0
            },
            {
                "route_index": 1,
                "miles_by_risk": {"Low": 100, "Moderate": 0, "High": 0, "Severe": 0, "NoTravel": 0},
                "avg_risk": 0.0,
                "duration_hours": 2.0
            }
        ]
        
        result = recommend_route(summaries)
        assert result["recommended_index"] == 1
    
    def test_no_travel_routes_rank_last(self):
        # route 0 has 50 severe miles but no NoTravel
        # route 1 has only 5 NoTravel miles but should rank worse
        summaries = [
            {
                "route_index": 0,
                "miles_by_risk": {"Low": 50, "Moderate": 0, "High": 0, "Severe": 50, "NoTravel": 0},
                "avg_risk": 1.5,
                "duration_hours": 2.0
            },
            {
                "route_index": 1,
                "miles_by_risk": {"Low": 95, "Moderate": 0, "High": 0, "Severe": 0, "NoTravel": 5},
                "avg_risk": 0.2,
                "duration_hours": 2.0
            }
        ]
        
        result = recommend_route(summaries)
        assert result["recommended_index"] == 0
        assert result["has_no_travel_warning"] == False
    
    def test_warns_when_all_routes_have_no_travel(self):
        summaries = [
            {
                "route_index": 0,
                "miles_by_risk": {"Low": 90, "Moderate": 0, "High": 0, "Severe": 0, "NoTravel": 10},
                "avg_risk": 0.4,
                "duration_hours": 2.0
            },
            {
                "route_index": 1,
                "miles_by_risk": {"Low": 80, "Moderate": 0, "High": 0, "Severe": 0, "NoTravel": 20},
                "avg_risk": 0.8,
                "duration_hours": 2.5
            }
        ]
        
        result = recommend_route(summaries)
        assert result["recommended_index"] == 0
        assert result["has_no_travel_warning"] == True
        assert any("WARNING" in r or "NoTravel" in r for r in result["reasons"])
    
    def test_strict_sort_key_not_weighted(self):
        # route 0: more severe but fewer high
        # route 1: fewer severe, more high
        # strict ordering means fewer severe wins regardless of high miles
        summaries = [
            {
                "route_index": 0,
                "miles_by_risk": {"Low": 0, "Moderate": 0, "High": 10, "Severe": 20, "NoTravel": 0},
                "avg_risk": 2.3,
                "duration_hours": 2.0
            },
            {
                "route_index": 1,
                "miles_by_risk": {"Low": 0, "Moderate": 0, "High": 80, "Severe": 19, "NoTravel": 0},
                "avg_risk": 2.2,
                "duration_hours": 2.0
            }
        ]
        
        result = recommend_route(summaries)
        # route 1 has 19 severe vs 20, so it wins despite 80 high miles
        assert result["recommended_index"] == 1
    
    def test_no_travel_routes_sorted_by_no_travel_miles(self):
        # when all routes have NoTravel, prefer the one with fewer NT miles
        summaries = [
            {
                "route_index": 0,
                "miles_by_risk": {"Low": 70, "Moderate": 0, "High": 0, "Severe": 10, "NoTravel": 20},
                "avg_risk": 1.0,
                "duration_hours": 2.0
            },
            {
                "route_index": 1,
                "miles_by_risk": {"Low": 85, "Moderate": 0, "High": 0, "Severe": 0, "NoTravel": 15},
                "avg_risk": 0.6,
                "duration_hours": 2.0
            }
        ]
        
        result = recommend_route(summaries)
        # route 1 has fewer NoTravel miles (15 vs 20), so it should win
        assert result["recommended_index"] == 1
        assert result["has_no_travel_warning"] == True
