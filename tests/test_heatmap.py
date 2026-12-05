import pytest
from datetime import datetime, timezone, timedelta
from routes.weather import build_checkpoint_heatmap_grid, _extract_weather_at_time
from routes.risk import RISK_LOW, RISK_MODERATE


class TestHeatmapGrid:
    def test_grid_shape(self):
        checkpoints = [
            {"distance_miles": 0, "eta": datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc)},
            {"distance_miles": 50, "eta": datetime(2025, 6, 15, 9, 0, 0, tzinfo=timezone.utc)},
            {"distance_miles": 100, "eta": datetime(2025, 6, 15, 10, 0, 0, tzinfo=timezone.utc)}
        ]
        raw_weather = [
            {"hourly": {"time": [], "wind_gusts_10m": [], "rain": [], "showers": [], "snowfall": []}},
            {"hourly": {"time": [], "wind_gusts_10m": [], "rain": [], "showers": [], "snowfall": []}},
            {"hourly": {"time": [], "wind_gusts_10m": [], "rain": [], "showers": [], "snowfall": []}}
        ]
        departure = datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc)
        
        grid = build_checkpoint_heatmap_grid(checkpoints, raw_weather, departure, 20000)
        
        assert len(grid) == 3
        for row in grid:
            assert len(row) == 48
    
    def test_offset_zero_matches_checkpoint_risk(self):
        departure = datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc)
        times = [f"2025-06-15T{h:02d}:00" for h in range(24)]
        times += [f"2025-06-16T{h:02d}:00" for h in range(24)]
        times += [f"2025-06-17T{h:02d}:00" for h in range(24)]
        
        checkpoints = [{"distance_miles": 0, "eta": departure}]
        raw_weather = [{
            "hourly": {
                "time": times,
                "wind_gusts_10m": [30] * len(times),
                "rain": [0] * len(times),
                "showers": [0] * len(times),
                "snowfall": [0] * len(times)
            }
        }]
        
        grid = build_checkpoint_heatmap_grid(checkpoints, raw_weather, departure, 20000)
        
        assert grid[0][0] == RISK_MODERATE
    
    def test_varying_conditions_across_hours(self):
        departure = datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc)
        times = [f"2025-06-15T{h:02d}:00" for h in range(24)]
        times += [f"2025-06-16T{h:02d}:00" for h in range(24)]
        times += [f"2025-06-17T{h:02d}:00" for h in range(24)]
        
        wind_values = [10] * 72
        wind_values[8] = 30
        wind_values[20] = 10
        
        checkpoints = [{"distance_miles": 0, "eta": departure}]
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
    
    def test_eta_offset_uses_actual_eta(self):
        departure = datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc)
        eta_2h = datetime(2025, 6, 15, 10, 0, 0, tzinfo=timezone.utc)
        
        times = [f"2025-06-15T{h:02d}:00" for h in range(24)]
        times += [f"2025-06-16T{h:02d}:00" for h in range(24)]
        times += [f"2025-06-17T{h:02d}:00" for h in range(24)]
        
        wind_values = [10] * 72
        wind_values[10] = 30
        
        checkpoints = [{"distance_miles": 100, "eta": eta_2h}]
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
    
    def test_outside_forecast_returns_none(self):
        departure = datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc)
        times = [f"2025-06-15T{h:02d}:00" for h in range(8, 24)]
        
        checkpoints = [{"distance_miles": 0, "eta": departure}]
        raw_weather = [{
            "hourly": {
                "time": times,
                "wind_gusts_10m": [10] * len(times),
                "rain": [0] * len(times),
                "showers": [0] * len(times),
                "snowfall": [0] * len(times)
            }
        }]
        
        grid = build_checkpoint_heatmap_grid(checkpoints, raw_weather, departure, 20000)
        
        assert grid[0][0] == RISK_LOW
        assert grid[0][47] is None


class TestExtractWeatherAtTime:
    def test_basic_extraction(self):
        target = datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc)
        times = [f"2025-06-15T{h:02d}:00" for h in range(24)]
        times += [f"2025-06-16T{h:02d}:00" for h in range(24)]
        
        weather_data = {
            "hourly": {
                "time": times,
                "wind_gusts_10m": [25.5] * len(times),
                "rain": [0.15] * len(times),
                "showers": [0.05] * len(times),
                "snowfall": [0] * len(times)
            }
        }
        
        result = _extract_weather_at_time(weather_data, target)
        
        assert result["wind_mph"] == 25.5
        assert result["rain_in_hr"] == 0.20
        assert result["snow_in_hr"] == 0
    
    def test_different_offsets_same_instant(self):
        times = [f"2025-06-15T{h:02d}:00" for h in range(24)]
        times += [f"2025-06-16T{h:02d}:00" for h in range(24)]
        
        wind_values = list(range(len(times)))
        
        weather_data = {
            "hourly": {
                "time": times,
                "wind_gusts_10m": wind_values,
                "rain": [0] * len(times),
                "showers": [0] * len(times),
                "snowfall": [0] * len(times)
            }
        }
        
        utc_time = datetime(2025, 6, 15, 14, 0, 0, tzinfo=timezone.utc)
        chicago_tz = timezone(timedelta(hours=-6))
        india_tz = timezone(timedelta(hours=5, minutes=30))
        
        chicago_time = utc_time.astimezone(chicago_tz)
        india_time = utc_time.astimezone(india_tz)
        
        result_utc = _extract_weather_at_time(weather_data, utc_time)
        result_chicago = _extract_weather_at_time(weather_data, chicago_time)
        result_india = _extract_weather_at_time(weather_data, india_time)
        
        assert result_utc["wind_mph"] == result_chicago["wind_mph"]
        assert result_utc["wind_mph"] == result_india["wind_mph"]
        assert result_utc["wind_mph"] == 14
    
    def test_outside_window_returns_none(self):
        times = [f"2025-06-15T{h:02d}:00" for h in range(12, 24)]
        
        weather_data = {
            "hourly": {
                "time": times,
                "wind_gusts_10m": [25] * len(times),
                "rain": [0] * len(times),
                "showers": [0] * len(times),
                "snowfall": [0] * len(times)
            }
        }
        
        early = datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc)
        late = datetime(2025, 6, 16, 12, 0, 0, tzinfo=timezone.utc)
        
        result_early = _extract_weather_at_time(weather_data, early)
        result_late = _extract_weather_at_time(weather_data, late)
        
        assert result_early["wind_mph"] is None
        assert result_late["wind_mph"] is None


class TestForecastWindow:
    def test_departure_40h_out_covers_full_heatmap(self):
        departure = datetime(2026, 12, 7, 2, 0, 0, tzinfo=timezone.utc)
        
        times = []
        base = datetime(2026, 12, 5, 10, 0, 0, tzinfo=timezone.utc)
        for h in range(100):
            t = base + timedelta(hours=h)
            times.append(t.strftime("%Y-%m-%dT%H:00"))
        
        checkpoints = [
            {"distance_miles": 0, "eta": departure},
            {"distance_miles": 50, "eta": departure + timedelta(hours=1)}
        ]
        raw_weather = [
            {
                "hourly": {
                    "time": times,
                    "wind_gusts_10m": [15.0] * len(times),
                    "rain": [0.0] * len(times),
                    "showers": [0.0] * len(times),
                    "snowfall": [0.0] * len(times)
                }
            },
            {
                "hourly": {
                    "time": times,
                    "wind_gusts_10m": [15.0] * len(times),
                    "rain": [0.0] * len(times),
                    "showers": [0.0] * len(times),
                    "snowfall": [0.0] * len(times)
                }
            }
        ]
        
        grid = build_checkpoint_heatmap_grid(checkpoints, raw_weather, departure, 20000)
        
        for cp_row in grid:
            for cell in cp_row:
                assert cell is not None, "Expected no null cells for 40h departure with adequate forecast"
