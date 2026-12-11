from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, FiniteFloat, model_validator


class ProviderError(Exception):
    def __init__(self, code: str, message: str, retry_after: float | None = None):
        self.code, self.message, self.retry_after = code, message, retry_after
        super().__init__(message)


class StationIdentity(BaseModel):
    external_id: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=200)
    latitude: FiniteFloat = Field(ge=-90, le=90)
    longitude: FiniteFloat = Field(ge=-180, le=180)
    operator: str | None = None
    metadata: dict = Field(default_factory=dict)


class Sample(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variable: str
    domain: Literal["air_quality", "weather"]
    kind: Literal["station_observation", "modelled_estimate", "external_forecast"]
    observed_at: AwareDatetime
    retrieved_at: AwareDatetime | None = None
    period_start: AwareDatetime
    period_end: AwareDatetime
    timestamp_semantics: Literal["instantaneous", "interval_average", "provider_timestamp_unknown"]
    value: FiniteFloat | None
    unit: str
    raw_unit: str
    latitude: FiniteFloat = Field(ge=-90, le=90)
    longitude: FiniteFloat = Field(ge=-180, le=180)
    flags: list[str] = Field(default_factory=list)
    station: StationIdentity | None = None
    external_series_key: str
    metadata: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def consistent(self):
        if self.period_end <= self.period_start:
            raise ValueError("Invalid measurement period")
        if (self.kind == "station_observation") != (self.station is not None):
            raise ValueError("Station identity must match observation kind")
        return self


class Batch(BaseModel):
    provider: str
    retrieved_at: AwareDatetime
    samples: list[Sample] = Field(default_factory=list)
    raw_payload: dict | list
    metadata: dict = Field(default_factory=dict)
    rejections: list[dict] = Field(default_factory=list)
    cache_hit: bool = False
    issued_at: datetime | None = None


SOURCE_INFO = {
    "open_meteo_air_quality": {
        "name": "Open-Meteo / CAMS global air quality",
        "source_url": "https://open-meteo.com/en/docs/air-quality-api",
        "license_url": "https://open-meteo.com/en/terms",
        "attribution": "Open-Meteo; CAMS global atmospheric composition forecasts (Copernicus Atmosphere Monitoring Service)",
    },
    "open_meteo_weather": {
        "name": "Open-Meteo weather models",
        "source_url": "https://open-meteo.com/en/docs",
        "license_url": "https://open-meteo.com/en/terms",
        "attribution": "Weather data by Open-Meteo and its documented upstream weather models",
    },
    "open_meteo_weather_archive": {
        "name": "Open-Meteo historical weather reanalysis",
        "source_url": "https://open-meteo.com/en/docs/historical-weather-api",
        "license_url": "https://open-meteo.com/en/terms",
        "attribution": "Open-Meteo historical weather; ERA5/ERA5-Land/IFS product metadata retained per request",
    },
    "openaq": {
        "name": "OpenAQ / upstream monitoring providers",
        "source_url": "https://docs.openaq.org/",
        "license_url": "https://docs.openaq.org/about/terms",
        "attribution": "OpenAQ and upstream owner/provider; station-specific licensing retained in source metadata",
    },
    "cpcb": {
        "name": "CPCB official dataset",
        "source_url": "https://data.gov.in/resource/real-time-air-quality-index-various-locations",
        "license_url": "https://www.data.gov.in/government-open-data-license-india",
        "attribution": "Central Pollution Control Board, Government of India; official dataset metadata retained",
    },
}
