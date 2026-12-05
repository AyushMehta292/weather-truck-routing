import pytest
from datetime import datetime, timedelta
from routes.checkpoints import sample_checkpoints, _haversine_m, _interpolate_point_at_distance


class TestHaversine:
    def test_same_point_is_zero(self):
        p = (40.0, -100.0)
        assert _haversine_m(p, p) == pytest.approx(0, abs=0.001)
    
    def test_known_distance(self):
        # roughly 111km per degree of latitude
        p1 = (40.0, -100.0)
        p2 = (41.0, -100.0)
        dist = _haversine_m(p1, p2)
        assert 110000 < dist < 112000


class TestInterpolation:
    def test_at_start(self):
        coords = [(40.0, -100.0), (41.0, -100.0)]
        point = _interpolate_point_at_distance(coords, 0)
        assert point == pytest.approx((40.0, -100.0), rel=0.001)
    
    def test_at_end(self):
        coords = [(40.0, -100.0), (41.0, -100.0)]
        total_dist = _haversine_m(coords[0], coords[1])
        point = _interpolate_point_at_distance(coords, total_dist)
        assert point == pytest.approx((41.0, -100.0), rel=0.001)
    
    def test_midpoint(self):
        coords = [(40.0, -100.0), (42.0, -100.0)]
        total_dist = _haversine_m(coords[0], coords[1])
        point = _interpolate_point_at_distance(coords, total_dist / 2)
        assert point[0] == pytest.approx(41.0, rel=0.01)


class TestSampleCheckpoints:
    def test_includes_start_and_end(self):
        route = {
            "distance_m": 50 * 1609.34,  # 50 miles
            "duration_s": 3600,
            "geometry": [(40.0, -100.0), (40.5, -100.0)],
            "steps": []
        }
        departure = datetime(2026, 1, 15, 8, 0, 0)
        
        checkpoints = sample_checkpoints(route, 25, departure)
        
        # should have start (0), 25, and end (50)
        assert len(checkpoints) >= 2
        assert checkpoints[0]["distance_miles"] == 0
        assert checkpoints[-1]["distance_miles"] == pytest.approx(50, rel=0.1)
    
    def test_eta_progresses(self):
        route = {
            "distance_m": 100 * 1609.34,
            "duration_s": 7200,  # 2 hours
            "geometry": [(40.0, -100.0), (41.0, -100.0)],
            "steps": []
        }
        departure = datetime(2026, 1, 15, 8, 0, 0)
        
        checkpoints = sample_checkpoints(route, 25, departure)
        
        # ETAs should be monotonically increasing
        for i in range(1, len(checkpoints)):
            assert checkpoints[i]["eta"] > checkpoints[i-1]["eta"]
        
        # final ETA should be departure + duration
        assert checkpoints[-1]["eta"] == departure + timedelta(seconds=7200)
    
    def test_interval_spacing(self):
        route = {
            "distance_m": 100 * 1609.34,
            "duration_s": 7200,
            "geometry": [(40.0, -100.0), (41.0, -100.0)],
            "steps": []
        }
        departure = datetime(2026, 1, 15, 8, 0, 0)
        
        checkpoints = sample_checkpoints(route, 25, departure)
        
        # should have checkpoints at 0, 25, 50, 75, 100
        distances = [cp["distance_miles"] for cp in checkpoints]
        assert 0 in distances
        assert any(24 < d < 26 for d in distances)
        assert any(49 < d < 51 for d in distances)
