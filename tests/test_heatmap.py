import pytest
from datetime import datetime
from routes.weather import build_checkpoint_heatmap_grid, extract_weather_at_offset
from routes.risk import RISK_LOW, RISK_MODERATE


class TestHeatmapGrid:
    def test_grid_shape(self):
        checkpoints = [
            {"distance_miles": 0},
            {"distance_miles": 50},
            {"distance_miles": 100}
        ]
        raw_weather = [
            {"hourly": {"time": [], "wind_gusts_10m": [], "rain": [], "showers": [], "snowfall": []}},
            {"hourly": {"time": [], "wind_gusts_10m": [], "rain": [], "showers": [], "snowfall": []}},
            {"hourly": {"time": [], "wind_gusts_10m": [], "rain": [], "showers": [], "snowfall": []}}
        ]
        departure = datetime(2024, 1, 15, 8, 0, 0)
        
        grid = build_checkpoint_heatmap_grid(checkpoints, raw_weather, departure, 20000)
        
        assert len(grid) == 3
        for row in grid:
            assert len(row) == 48
    
    def test_offset_zero_matches_checkpoint_risk(self):
        departure = datetime(2024, 1, 15, 8, 0, 0)
        times = [f"2024-01-15T{h:02d}:00" for h in range(24)]
        times += [f"2024-01-16T{h:02d}:00" for h in range(24)]
        times += [f"2024-01-17T{h:02d}:00" for h in range(24)]
        
        checkpoints = [{"distance_miles": 0}]
        raw_weather = [{
            "hourly": {
                "time": times,
                "wind_gusts_10m": [30] * len(times),  # 30 mph = Moderate
                "rain": [0] * len(times),
                "showers": [0] * len(times),
                "snowfall": [0] * len(times)
            }
        }]
        
        grid = build_checkpoint_heatmap_grid(checkpoints, raw_weather, departure, 20000)
        
        # offset 0 at distance 0 should use the departure hour forecast
        # 30 mph wind = Moderate risk
        assert grid[0][0] == RISK_MODERATE
    
    def test_varying_conditions_across_hours(self):
        departure = datetime(2024, 1, 15, 8, 0, 0)
        times = [f"2024-01-15T{h:02d}:00" for h in range(24)]
        times += [f"2024-01-16T{h:02d}:00" for h in range(24)]
        times += [f"2024-01-17T{h:02d}:00" for h in range(24)]
        
        # departure is at 8:00, so times[8] is hour 0 of the trip
        wind_values = [10] * 72
        wind_values[8] = 30   # departure+0h = Moderate
        wind_values[20] = 10  # departure+12h = Low (8+12=20)
        
        checkpoints = [{"distance_miles": 0}]
        raw_weather = [{
            "hourly": {
                "time": times,
                "wind_gusts_10m": wind_values,
                "rain": [0] * len(times),
                "showers": [0] * len(times),
                "snowfall": [0] * len(times)
            }
        }]
        
        grid = build_checkpoint_heatmap_grid(checkpoints, raw_weather, departure, 20000)
        
        assert grid[0][0] == RISK_MODERATE
        assert grid[0][12] == RISK_LOW


class TestExtractWeatherAtOffset:
    def test_basic_extraction(self):
        departure = datetime(2024, 1, 15, 8, 0, 0)
        times = [f"2024-01-15T{h:02d}:00" for h in range(24)]
        times += [f"2024-01-16T{h:02d}:00" for h in range(24)]
        
        weather_data = {
            "hourly": {
                "time": times,
                "wind_gusts_10m": [25.5] * len(times),
                "rain": [0.15] * len(times),
                "showers": [0.05] * len(times),
                "snowfall": [0] * len(times)
            }
        }
        
        result = extract_weather_at_offset(weather_data, departure, 0, 0)
        
        assert result["wind_mph"] == 25.5
        assert result["rain_in_hr"] == 0.20  # rain + showers
        assert result["snow_in_hr"] == 0
