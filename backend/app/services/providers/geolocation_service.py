from pydantic import ValidationError

from app.schemas import LocationCreate
from app.services.providers.types import ProviderError


class GeolocationProvider:
    """Explicit city searches use Open-Meteo/GeoNames, not public Nominatim."""

    def __init__(self, http):
        self.http = http

    @staticmethod
    def candidate(row):
        try:
            identifier = int(row["id"])
            location = LocationCreate(
                name=row["name"],
                country_code=row["country_code"],
                region=row.get("admin1"),
                latitude=row["latitude"],
                longitude=row["longitude"],
                timezone=row["timezone"],
                geocoder_ref=f"open_meteo:{identifier}",
            )
            return {
                "provider_id": identifier,
                **location.model_dump(),
                "attribution": "Open-Meteo Geocoding / GeoNames",
            }
        except (KeyError, ValueError, TypeError, ValidationError):
            raise ProviderError(
                "INVALID_RESPONSE", "Geocoder returned invalid location metadata"
            ) from None

    def search(self, name, country="IN"):
        result = self.http.get(
            "geocoding",
            "https://geocoding-api.open-meteo.com/v1/search",
            {
                "name": name,
                **({"countryCode": country} if country != "ALL" else {}),
                "count": 10,
                "language": "en",
                "format": "json",
            },
            ttl=86400,
        )
        if not isinstance(result.body, dict) or not isinstance(
            result.body.get("results", []), list
        ):
            raise ProviderError("INVALID_RESPONSE", "Geocoder returned an invalid result list")
        return [self.candidate(row) for row in result.body.get("results", [])]

    def resolve(self, identifier):
        result = self.http.get(
            "geocoding",
            "https://geocoding-api.open-meteo.com/v1/get",
            {"id": identifier},
            ttl=86400,
        )
        candidate = self.candidate(result.body)
        if candidate["provider_id"] != identifier:
            raise ProviderError("INVALID_RESPONSE", "Geocoder returned a mismatched identifier")
        return candidate
