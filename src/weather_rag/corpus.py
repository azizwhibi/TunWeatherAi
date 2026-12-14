"""Language-neutral corpus data model and climate calculations."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

LANGUAGES: tuple[str, ...] = ("en", "fr", "ar")


@dataclass(frozen=True)
class Location:
    key: str
    name_en: str
    name_fr: str
    name_ar: str
    latitude: float
    longitude: float

    def name(self, language: str) -> str:
        if language == "fr":
            return self.name_fr
        if language == "ar":
            return self.name_ar
        return self.name_en


LOCATIONS: tuple[Location, ...] = (
    Location("tunis", "Tunis", "Tunis", "تونس", 36.8065, 10.1815),
    Location("sousse", "Sousse", "Sousse", "سوسة", 35.8256, 10.6084),
    Location("sfax", "Sfax", "Sfax", "صفاقس", 34.7406, 10.7603),
    Location("tozeur", "Tozeur", "Tozeur", "توزر", 33.9197, 8.1335),
    Location("tabarka", "Tabarka", "Tabarka", "طبرقة", 36.9544, 8.7581),
    Location("djerba", "Djerba", "Djerba", "جربة", 33.8756, 10.8570),
    Location("jendouba", "Jendouba", "Jendouba", "جندوبة", 36.5011, 8.7802),
)

LOCATION_BY_KEY: dict[str, Location] = {location.key: location for location in LOCATIONS}


@dataclass(frozen=True)
class CurrentConditions:
    observed_at: str
    temperature_c: float
    apparent_temperature_c: float
    humidity_pct: float
    precipitation_mm: float
    weather_code: int
    wind_speed_kmh: float


@dataclass(frozen=True)
class ForecastDay:
    date: str
    weather_code: int
    temp_max_c: float
    temp_min_c: float
    precipitation_sum_mm: float
    wind_speed_max_kmh: float


@dataclass(frozen=True)
class MonthlyNormal:
    month: int
    temp_max_c: float
    temp_min_c: float
    precipitation_mm: float
    wind_max_kmh: float


@dataclass(frozen=True)
class LocationWeather:
    location: Location
    current: CurrentConditions
    forecast: tuple[ForecastDay, ...]
    normals: tuple[MonthlyNormal, ...]


@dataclass(frozen=True)
class WeatherDataset:
    generated_at: str
    generated_at_local: str
    normal_period_start: str
    normal_period_end: str
    forecast_source: str
    archive_source: str
    locations: tuple[LocationWeather, ...]

    def location(self, key: str) -> LocationWeather:
        for item in self.locations:
            if item.location.key == key:
                return item
        raise KeyError(key)


@dataclass(frozen=True)
class AnnualSummary:
    avg_high_c: float
    avg_low_c: float
    annual_precipitation_mm: float
    avg_wind_max_kmh: float


def _mean(values: Iterable[float]) -> float:
    items = list(values)
    if not items:
        return 0.0
    return sum(items) / len(items)


def annual_summary(normals: Iterable[MonthlyNormal]) -> AnnualSummary:
    items = list(normals)
    return AnnualSummary(
        avg_high_c=round(_mean(item.temp_max_c for item in items), 1),
        avg_low_c=round(_mean(item.temp_min_c for item in items), 1),
        annual_precipitation_mm=round(sum(item.precipitation_mm for item in items), 1),
        avg_wind_max_kmh=round(_mean(item.wind_max_kmh for item in items), 1),
    )


def best_months(normals: Iterable[MonthlyNormal], count: int = 3) -> tuple[int, ...]:
    """Pick months closest to mild, dry weather using a simple deterministic score."""

    def score(item: MonthlyNormal) -> tuple[float, int]:
        # Prefer highs near 24 C, then lower rainfall and wind.
        return (
            abs(item.temp_max_c - 24.0) + item.precipitation_mm * 0.45 + item.wind_max_kmh * 0.08,
            item.month,
        )

    ranked = sorted(normals, key=score)
    return tuple(item.month for item in ranked[:count])


def format_number(value: float, digits: int = 1) -> str:
    """Stable decimal formatting across all three languages."""

    return f"{value:.{digits}f}"
