import math
from datetime import UTC, datetime

from app.services.providers.types import ProviderError

CANONICAL = {
    "pm25": "µg/m³",
    "pm10": "µg/m³",
    "no2": "µg/m³",
    "so2": "µg/m³",
    "o3": "µg/m³",
    "nh3": "µg/m³",
    "pb": "µg/m³",
    "co": "mg/m³",
    "temperature": "°C",
    "humidity": "%",
    "wind_speed": "m/s",
}


def normalize(variable, raw_value, raw_unit):
    if variable not in CANONICAL:
        raise ProviderError("UNSUPPORTED_VARIABLE", "Provider variable is unsupported")
    unit = str(raw_unit).strip().replace("μ", "µ").replace("³", "3").replace("^", "")
    conversions = {
        "µg/m3": ("mass", 0.001 if variable == "co" else 1),
        "ug/m3": ("mass", 0.001 if variable == "co" else 1),
        "mg/m3": ("mass", 1 if variable == "co" else 1000),
        "°C": ("temperature", 1),
        "C": ("temperature", 1),
        "%": ("humidity", 1),
        "m/s": ("wind_speed", 1),
        "km/h": ("wind_speed", 1 / 3.6),
    }
    if unit not in conversions:
        raise ProviderError(
            "UNKNOWN_UNIT", "Unit cannot be normalized without verified assumptions"
        )
    domain, factor = conversions[unit]
    expected = variable if variable in {"temperature", "humidity", "wind_speed"} else "mass"
    if domain != expected:
        raise ProviderError("UNIT_MISMATCH", "Unit does not match variable")
    if raw_value is None or raw_value == "" or raw_value == "NA":
        return None, CANONICAL[variable], ["missing_value"]
    if isinstance(raw_value, bool):
        raise ProviderError("INVALID_VALUE", "Boolean is not an environmental measurement")
    try:
        value = float(raw_value) * factor
    except (ValueError, TypeError, OverflowError):
        raise ProviderError("INVALID_VALUE", "Measurement must be numeric") from None
    if not math.isfinite(value) or (variable != "temperature" and value < 0):
        raise ProviderError(
            "INVALID_VALUE", "Measurement is non-finite or outside its valid domain"
        )
    if variable == "humidity" and value > 100:
        raise ProviderError("INVALID_VALUE", "Humidity must be between zero and 100")
    return value, CANONICAL[variable], ["unit_converted"] if factor != 1 else []


def parse_time(value, *, assume_utc=False):
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            if not assume_utc:
                raise ValueError()
            stamp = stamp.replace(tzinfo=UTC)
        return stamp.astimezone(UTC)
    except (ValueError, TypeError):
        raise ProviderError(
            "INVALID_TIMESTAMP", "Provider timestamp is invalid or lacks timezone"
        ) from None
