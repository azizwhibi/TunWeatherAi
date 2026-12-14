"""Open-Meteo fetching, parsing, and climate-normal calculations."""

from __future__ import annotations

import json
import time
from collections import defaultdict
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from .config import Settings, load_settings
from .corpus import (
    LOCATIONS,
    CurrentConditions,
    ForecastDay,
    Location,
    LocationWeather,
    MonthlyNormal,
    WeatherDataset,
)


class OpenMeteoError(RuntimeError):
    """Raised when Open-Meteo data cannot be fetched or parsed."""


CURRENT_FIELDS = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,"
    "precipitation,weather_code,wind_speed_10m"
)
DAILY_FIELDS = (
    "weather_code,temperature_2m_max,temperature_2m_min,"
    "precipitation_sum,wind_speed_10m_max"
)
ARCHIVE_FIELDS = "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max"


def _number(value: Any) -> float:
    if value is None:
        raise OpenMeteoError("Open-Meteo returned a null numeric value")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise OpenMeteoError(f"Open-Meteo returned a non-numeric value: {value!r}") from exc


def _integer(value: Any) -> int:
    return int(round(_number(value)))


def fetch_forecast_params(location: Location, timezone_name: str) -> dict[str, Any]:
    return {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "current": CURRENT_FIELDS,
        "daily": DAILY_FIELDS,
        "timezone": timezone_name,
        "forecast_days": 7,
    }


def fetch_archive_params(location: Location, start_date: date, end_date: date, timezone_name: str) -> dict[str, Any]:
    return {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "daily": ARCHIVE_FIELDS,
        "timezone": timezone_name,
    }


def _retry_after_seconds(response: httpx.Response) -> float | None:
    raw = response.headers.get("Retry-After")
    if not raw:
        return None
    try:
        return max(1.0, float(raw))
    except ValueError:
        return None


def _get_json(
    client: httpx.Client,
    url: str,
    params: Mapping[str, Any],
    *,
    attempts: int = 4,
    retry_delay: float = 2.0,
) -> dict[str, Any]:
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            response = client.get(url, params=params)
            if response.status_code == 429 and attempt < attempts - 1:
                wait = _retry_after_seconds(response) or (retry_delay * (2**attempt) * 2)
                time.sleep(wait)
                last_error = OpenMeteoError("Open-Meteo rate limit reached")
                continue
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise OpenMeteoError("Open-Meteo returned a non-object JSON payload")
            return payload
        except (httpx.HTTPError, ValueError, OpenMeteoError) as exc:
            last_error = exc
            if attempt < attempts - 1 and retry_delay > 0:
                time.sleep(retry_delay * (2**attempt))
    raise OpenMeteoError(f"Open-Meteo request failed for {url}: {last_error}") from last_error


def fetch_raw_responses(
    settings: Settings | None = None,
    *,
    today: date | None = None,
    client: httpx.Client | None = None,
    retry_delay: float = 2.0,
    request_pause: float = 0.75,
) -> dict[str, Any]:
    """Fetch forecast and historical archive responses for every configured location."""

    cfg = settings or load_settings()
    tz = ZoneInfo(cfg.update_timezone)
    current_day = today or datetime.now(tz).date()
    start_date = current_day - timedelta(days=3652)
    end_date = current_day - timedelta(days=5)
    if end_date <= start_date:
        raise OpenMeteoError("Archive end date must be after start date")

    owns_client = client is None
    http_client = client or httpx.Client(timeout=30.0, follow_redirects=True)
    try:
        forecast: dict[str, Any] = {}
        archive: dict[str, Any] = {}
        for index, location in enumerate(LOCATIONS):
            if index and request_pause > 0:
                time.sleep(request_pause)
            forecast[location.key] = _get_json(
                http_client,
                cfg.open_meteo_forecast_url,
                fetch_forecast_params(location, cfg.update_timezone),
                retry_delay=retry_delay,
            )
            if request_pause > 0:
                time.sleep(request_pause)
            archive[location.key] = _get_json(
                http_client,
                cfg.open_meteo_archive_url,
                fetch_archive_params(location, start_date, end_date, cfg.update_timezone),
                retry_delay=retry_delay,
            )
    finally:
        if owns_client:
            http_client.close()

    return {
        "generated_at": datetime.now(tz).isoformat(timespec="seconds"),
        "normal_period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
        "forecast": forecast,
        "archive": archive,
    }


def parse_forecast(location: Location, payload: Mapping[str, Any]) -> tuple[CurrentConditions, tuple[ForecastDay, ...]]:
    current_raw = payload.get("current")
    daily_raw = payload.get("daily")
    if not isinstance(current_raw, Mapping):
        raise OpenMeteoError(f"Missing current block for {location.key}")
    if not isinstance(daily_raw, Mapping):
        raise OpenMeteoError(f"Missing daily block for {location.key}")

    current = CurrentConditions(
        observed_at=str(current_raw.get("time", "")),
        temperature_c=_number(current_raw.get("temperature_2m")),
        apparent_temperature_c=_number(current_raw.get("apparent_temperature")),
        humidity_pct=_number(current_raw.get("relative_humidity_2m")),
        precipitation_mm=_number(current_raw.get("precipitation")),
        weather_code=_integer(current_raw.get("weather_code")),
        wind_speed_kmh=_number(current_raw.get("wind_speed_10m")),
    )

    times = daily_raw.get("time") or []
    codes = daily_raw.get("weather_code") or []
    highs = daily_raw.get("temperature_2m_max") or []
    lows = daily_raw.get("temperature_2m_min") or []
    rain = daily_raw.get("precipitation_sum") or []
    winds = daily_raw.get("wind_speed_10m_max") or []
    if not times:
        raise OpenMeteoError(f"Missing daily forecast for {location.key}")
    lengths = {len(times), len(codes), len(highs), len(lows), len(rain), len(winds)}
    if len(lengths) != 1:
        raise OpenMeteoError(f"Mismatched daily forecast arrays for {location.key}")

    forecast = tuple(
        ForecastDay(
            date=str(times[index]),
            weather_code=_integer(codes[index]),
            temp_max_c=_number(highs[index]),
            temp_min_c=_number(lows[index]),
            precipitation_sum_mm=_number(rain[index]),
            wind_speed_max_kmh=_number(winds[index]),
        )
        for index in range(len(times))
    )
    return current, forecast


def _round(value: float) -> float:
    return round(value, 1)


def compute_monthly_normals(location: Location, payload: Mapping[str, Any]) -> tuple[MonthlyNormal, ...]:
    daily_raw = payload.get("daily")
    if not isinstance(daily_raw, Mapping):
        raise OpenMeteoError(f"Missing archive daily block for {location.key}")

    times = daily_raw.get("time") or []
    highs = daily_raw.get("temperature_2m_max") or []
    lows = daily_raw.get("temperature_2m_min") or []
    rain = daily_raw.get("precipitation_sum") or []
    winds = daily_raw.get("wind_speed_10m_max") or []
    if not times:
        raise OpenMeteoError(f"Missing archive daily data for {location.key}")
    lengths = {len(times), len(highs), len(lows), len(rain), len(winds)}
    if len(lengths) != 1:
        raise OpenMeteoError(f"Mismatched archive arrays for {location.key}")

    highs_by_month: dict[int, list[float]] = defaultdict(list)
    lows_by_month: dict[int, list[float]] = defaultdict(list)
    winds_by_month: dict[int, list[float]] = defaultdict(list)
    rain_by_year_month: dict[tuple[int, int], list[float]] = defaultdict(list)

    for index, raw_day in enumerate(times):
        try:
            day = date.fromisoformat(str(raw_day))
        except ValueError as exc:
            raise OpenMeteoError(f"Invalid archive date for {location.key}: {raw_day!r}") from exc
        month = day.month
        if highs[index] is not None:
            highs_by_month[month].append(_number(highs[index]))
        if lows[index] is not None:
            lows_by_month[month].append(_number(lows[index]))
        if winds[index] is not None:
            winds_by_month[month].append(_number(winds[index]))
        if rain[index] is not None:
            rain_by_year_month[(day.year, month)].append(_number(rain[index]))

    normals: list[MonthlyNormal] = []
    for month in range(1, 13):
        high_values = highs_by_month.get(month, [])
        low_values = lows_by_month.get(month, [])
        wind_values = winds_by_month.get(month, [])
        monthly_totals = [
            sum(values)
            for (year, month_key), values in rain_by_year_month.items()
            if month_key == month and values
        ]
        if not high_values or not low_values or not wind_values or not monthly_totals:
            raise OpenMeteoError(f"Incomplete archive data for {location.key}, month {month}")
        normals.append(
            MonthlyNormal(
                month=month,
                temp_max_c=_round(sum(high_values) / len(high_values)),
                temp_min_c=_round(sum(low_values) / len(low_values)),
                precipitation_mm=_round(sum(monthly_totals) / len(monthly_totals)),
                wind_max_kmh=_round(sum(wind_values) / len(wind_values)),
            )
        )
    return tuple(normals)


def _parse_timestamp(value: str | datetime | None, tz_name: str) -> datetime:
    if isinstance(value, datetime):
        timestamp = value
    elif value:
        timestamp = datetime.fromisoformat(value)
    else:
        timestamp = datetime.now(UTC)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)
    return timestamp.astimezone(ZoneInfo(tz_name))


def raw_to_dataset(
    raw: Mapping[str, Any],
    settings: Settings | None = None,
    *,
    generated_at: str | datetime | None = None,
) -> WeatherDataset:
    cfg = settings or load_settings()
    forecast_raw = raw.get("forecast")
    archive_raw = raw.get("archive")
    if not isinstance(forecast_raw, Mapping) or not isinstance(archive_raw, Mapping):
        raise OpenMeteoError("Raw dataset must contain forecast and archive mappings")

    timestamp = _parse_timestamp(generated_at if generated_at is not None else raw.get("generated_at"), cfg.update_timezone)
    normal_period = raw.get("normal_period")
    if isinstance(normal_period, Mapping):
        period_start = str(normal_period.get("start", ""))
        period_end = str(normal_period.get("end", ""))
    else:
        first = forecast_raw.get(LOCATIONS[0].key, {})
        archive_first = archive_raw.get(LOCATIONS[0].key, {})
        times = (archive_first.get("daily") or {}).get("time") or []
        period_start = str(times[0]) if times else ""
        period_end = str(times[-1]) if times else ""
        _ = first

    locations: list[LocationWeather] = []
    for location in LOCATIONS:
        forecast_payload = forecast_raw.get(location.key)
        archive_payload = archive_raw.get(location.key)
        if not isinstance(forecast_payload, Mapping) or not isinstance(archive_payload, Mapping):
            raise OpenMeteoError(f"Missing forecast or archive payload for {location.key}")
        current, forecast = parse_forecast(location, forecast_payload)
        normals = compute_monthly_normals(location, archive_payload)
        locations.append(
            LocationWeather(
                location=location,
                current=current,
                forecast=forecast,
                normals=normals,
            )
        )

    local_display = timestamp.strftime("%Y-%m-%d %H:%M") + f" ({cfg.update_timezone})"
    return WeatherDataset(
        generated_at=timestamp.isoformat(timespec="seconds"),
        generated_at_local=local_display,
        normal_period_start=period_start,
        normal_period_end=period_end,
        forecast_source=cfg.open_meteo_forecast_url,
        archive_source=cfg.open_meteo_archive_url,
        locations=tuple(locations),
    )


def fetch_dataset(
    settings: Settings | None = None,
    *,
    today: date | None = None,
    client: httpx.Client | None = None,
) -> tuple[WeatherDataset, dict[str, Any]]:
    cfg = settings or load_settings()
    raw = fetch_raw_responses(cfg, today=today, client=client)
    return raw_to_dataset(raw, cfg), raw


def load_fixture_raw(fixtures_dir: Path | str) -> dict[str, Any]:
    directory = Path(fixtures_dir)
    forecast_path = directory / "open_meteo_forecast.json"
    archive_path = directory / "open_meteo_archive.json"
    if not forecast_path.exists() or not archive_path.exists():
        raise OpenMeteoError(f"Fixture files not found in {directory}")
    forecast = json.loads(forecast_path.read_text(encoding="utf-8"))
    archive = json.loads(archive_path.read_text(encoding="utf-8"))
    first_archive = archive.get(LOCATIONS[0].key, {})
    times = (first_archive.get("daily") or {}).get("time") or []
    normal_period = {
        "start": str(times[0]) if times else "",
        "end": str(times[-1]) if times else "",
    }
    return {"normal_period": normal_period, "forecast": forecast, "archive": archive}
