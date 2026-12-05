import json
import pytest
from datetime import datetime, timedelta, timezone
from django.test import Client


@pytest.fixture
def client():
    return Client()


def future_departure(hours=2):
    """Return an ISO datetime string hours from now."""
    dt = datetime.now(timezone.utc) + timedelta(hours=hours)
    return dt.isoformat()


class TestRoutesEndpoint:
    def test_missing_origin(self, client):
        resp = client.post(
            "/api/routes/",
            data=json.dumps({"destination": "Denver", "departure": future_departure()}),
            content_type="application/json"
        )
        assert resp.status_code == 400
        assert "origin" in resp.json()["error"]
    
    def test_missing_destination(self, client):
        resp = client.post(
            "/api/routes/",
            data=json.dumps({"origin": "Chicago", "departure": future_departure()}),
            content_type="application/json"
        )
        assert resp.status_code == 400
        assert "destination" in resp.json()["error"]
    
    def test_invalid_interval(self, client):
        resp = client.post(
            "/api/routes/",
            data=json.dumps({
                "origin": "Chicago, IL",
                "destination": "Denver, CO",
                "departure": future_departure(),
                "checkpoint_interval_miles": 15
            }),
            content_type="application/json"
        )
        assert resp.status_code == 400
        assert "10, 25, or 50" in resp.json()["error"]
    
    def test_invalid_json(self, client):
        resp = client.post(
            "/api/routes/",
            data="not json",
            content_type="application/json"
        )
        assert resp.status_code == 400
        assert "Invalid JSON" in resp.json()["error"]
    
    def test_bad_datetime(self, client):
        resp = client.post(
            "/api/routes/",
            data=json.dumps({
                "origin": "Chicago",
                "destination": "Denver",
                "departure": "not-a-date"
            }),
            content_type="application/json"
        )
        assert resp.status_code == 400
        assert "datetime" in resp.json()["error"]
    
    def test_departure_in_past(self, client):
        past = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
        resp = client.post(
            "/api/routes/",
            data=json.dumps({
                "origin": "Chicago",
                "destination": "Denver",
                "departure": past
            }),
            content_type="application/json"
        )
        assert resp.status_code == 400
        assert "past" in resp.json()["error"].lower()
    
    def test_departure_too_far_future(self, client):
        far_future = (datetime.now(timezone.utc) + timedelta(hours=50)).isoformat()
        resp = client.post(
            "/api/routes/",
            data=json.dumps({
                "origin": "Chicago",
                "destination": "Denver",
                "departure": far_future
            }),
            content_type="application/json"
        )
        assert resp.status_code == 400
        assert "48 hours" in resp.json()["error"]


    def test_null_body(self, client):
        resp = client.post(
            "/api/routes/",
            data="null",
            content_type="application/json"
        )
        assert resp.status_code == 400
        assert "object required" in resp.json()["error"]
    
    def test_array_body(self, client):
        resp = client.post(
            "/api/routes/",
            data="[1]",
            content_type="application/json"
        )
        assert resp.status_code == 400
        assert "object required" in resp.json()["error"]
    
    def test_non_finite_load(self, client):
        resp = client.post(
            "/api/routes/",
            data=json.dumps({
                "origin": "Chicago",
                "destination": "Denver",
                "departure": future_departure(),
                "load_lb": float('inf')
            }),
            content_type="application/json"
        )
        assert resp.status_code == 400
        assert "finite" in resp.json()["error"]


class TestHealthEndpoint:
    def test_health_ok(self, client):
        resp = client.get("/api/health/")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
