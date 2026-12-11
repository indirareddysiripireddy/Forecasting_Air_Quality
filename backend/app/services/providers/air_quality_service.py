from app.services.providers.open_meteo import AIR_VARIABLES, OpenMeteoBase


class AirQualityProvider(OpenMeteoBase):
    code = "open_meteo_air_quality"
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    domain, archive, variables = "air_quality", False, AIR_VARIABLES
