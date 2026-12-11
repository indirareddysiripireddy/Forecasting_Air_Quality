from dataclasses import asdict, dataclass

FEATURE_SCHEMA = "hourly-causal-v1"
TARGETS = ("pm25", "pm10", "no2", "so2", "co", "o3", "nh3", "pb")
HORIZONS = (1, 6, 12, 24, 48, 72)
WEATHER = ("temperature", "humidity", "wind_speed")


class MLUnavailable(Exception):
    def __init__(self, code, message, details=None):
        self.code, self.message, self.details = code, message, details or {}
        super().__init__(message)


@dataclass(frozen=True)
class TrainingPolicy:
    min_history_days: int = 90
    min_coverage: float = 0.8
    min_train_days: int = 30
    min_holdout_days: int = 14
    purge_hours: int = 72
    seed: int = 42
    mape_min_actual: float = 1.0

    def to_dict(self):
        return asdict(self)
