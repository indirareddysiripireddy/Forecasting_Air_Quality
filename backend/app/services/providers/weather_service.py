from app.services.providers.open_meteo import WEATHER_VARIABLES, OpenMeteoBase


class WeatherProvider(OpenMeteoBase):
    code = "open_meteo_weather"
    url = "https://api.open-meteo.com/v1/forecast"
    domain, archive, variables = "weather", False, WEATHER_VARIABLES


class HistoricalWeatherProvider(WeatherProvider):
    code = "open_meteo_weather_archive"
    url = "https://archive-api.open-meteo.com/v1/archive"
    archive = True
