from app.services.providers.air_quality_service import AirQualityProvider
from app.services.providers.cpcb_service import CPCBProvider
from app.services.providers.openaq_service import OpenAQProvider
from app.services.providers.types import ProviderError
from app.services.providers.weather_service import HistoricalWeatherProvider, WeatherProvider


def provider_for(code, http, settings):
    providers = {
        "open_meteo_air_quality": lambda: AirQualityProvider(http),
        "open_meteo_weather": lambda: WeatherProvider(http),
        "open_meteo_weather_archive": lambda: HistoricalWeatherProvider(http),
        "openaq": lambda: OpenAQProvider(http, settings),
        "cpcb": lambda: CPCBProvider(http, settings),
    }
    if code not in providers:
        raise ProviderError("UNKNOWN_PROVIDER", "Provider is unsupported")
    return providers[code]()
