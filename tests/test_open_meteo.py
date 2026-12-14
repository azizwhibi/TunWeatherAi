from __future__ import annotations

from datetime import date

import httpx
import pytest

from weather_rag.corpus import LOCATIONS, annual_summary, best_months, format_number
from weather_rag.open_meteo import (
    OpenMeteoError,
    _get_json,
    fetch_raw_responses,
    raw_to_dataset,
)


def test_dataset_has_seven_locations_including_jendouba(fixture_dataset):
    keys = [item.location.key for item in fixture_dataset.locations]
    assert keys == [location.key for location in LOCATIONS]
    assert "jendouba" in keys
    assert len(keys) == 7


def test_forecast_and_normals_are_complete(fixture_dataset):
    for item in fixture_dataset.locations:
        assert len(item.forecast) == 7
        assert len(item.normals) == 12
        assert [normal.month for normal in item.normals] == list(range(1, 13))
        for normal in item.normals:
            assert normal.temp_max_c > normal.temp_min_c
            assert normal.precipitation_mm >= 0
            assert normal.wind_max_kmh >= 0


def test_best_months_and_annual_summary(fixture_dataset):
    tunis = fixture_dataset.location("tunis")
    summary = annual_summary(tunis.normals)
    assert 10 < summary.avg_high_c < 35
    assert 0 < summary.avg_low_c < 25
    assert summary.annual_precipitation_mm >= 0
    months = best_months(tunis.normals)
    assert len(months) == 3
    assert all(1 <= month <= 12 for month in months)
    assert len(set(months)) == 3
    assert format_number(21.25) == "21.2" or format_number(21.25) == "21.3"


def test_raw_to_dataset_requires_all_locations(fixture_raw, fixture_settings):
    broken = {"forecast": dict(fixture_raw["forecast"]), "archive": dict(fixture_raw["archive"])}
    del broken["archive"]["jendouba"]
    with pytest.raises(OpenMeteoError):
        raw_to_dataset(broken, fixture_settings, generated_at="2026-12-14T10:00:00+01:00")


def test_get_json_retries_then_succeeds():
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] == 1:
            return httpx.Response(503, json={"error": True})
        return httpx.Response(200, json={"ok": True})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        payload = _get_json(client, "https://example.test/data", {}, attempts=3, retry_delay=0)
    assert payload == {"ok": True}
    assert calls["count"] == 2


def test_get_json_retries_after_rate_limit(monkeypatch):
    calls = {"count": 0}
    sleeps: list[float] = []
    monkeypatch.setattr("weather_rag.open_meteo.time.sleep", lambda value: sleeps.append(value))

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] == 1:
            return httpx.Response(429, headers={"Retry-After": "7"}, json={"error": True})
        return httpx.Response(200, json={"ok": True})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        payload = _get_json(client, "https://example.test/data", {}, attempts=3, retry_delay=0.1)
    assert payload == {"ok": True}
    assert calls["count"] == 2
    assert sleeps and sleeps[0] == 7.0


def test_fetch_raw_responses_uses_mock_transport(fixture_raw, fixture_settings):
    by_coords = {
        (round(location.latitude, 4), round(location.longitude, 4)): location.key
        for location in LOCATIONS
    }

    def handler(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        key = by_coords[
            (round(float(params["latitude"]), 4), round(float(params["longitude"]), 4))
        ]
        if "archive" in request.url.path:
            return httpx.Response(200, json=fixture_raw["archive"][key])
        return httpx.Response(200, json=fixture_raw["forecast"][key])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        raw = fetch_raw_responses(
            fixture_settings,
            today=date(2026, 12, 14),
            client=client,
            retry_delay=0,
            request_pause=0,
        )

    assert set(raw["forecast"]) == {location.key for location in LOCATIONS}
    assert set(raw["archive"]) == {location.key for location in LOCATIONS}
    assert raw["normal_period"] == {"start": "2016-12-14", "end": "2026-12-09"}
    dataset = raw_to_dataset(raw, fixture_settings)
    assert dataset.generated_at
    assert len(dataset.locations) == 7
