import numpy as np
import pandas as pd

from app.ml.policy import WEATHER, MLUnavailable

LAGS = (1, 3, 6, 12, 24, 48, 72, 168)
WINDOWS = (3, 6, 12, 24)


def build_features(
    values, available, target, horizon, timezone, *, mode="strict", availability_cutoff=None
):
    if target not in values or not 1 <= horizon <= 72:
        raise MLUnavailable(
            "UNSUPPORTED_TARGET_OR_HORIZON", "Target or forecast horizon is unsupported"
        )
    index = values.index
    cutoff = (
        pd.Series(index, index=index)
        if availability_cutoff is None
        else pd.Series(pd.Timestamp(availability_cutoff), index=index)
    )
    features = pd.DataFrame(index=index)

    def past(variable, lag):
        if variable not in values:
            return pd.Series(np.nan, index=index)
        shifted = values[variable].shift(lag)
        if mode == "strict":
            shifted = shifted.where(available[variable].shift(lag) <= cutoff)
        return shifted

    for lag in LAGS:
        features[f"target_lag_{lag}"] = past(target, lag)
    # Each element in a rolling window is availability-masked relative to this
    # forecast origin. No centered windows, interpolation or backfill.
    for window in WINDOWS:
        stack = pd.concat([past(target, lag) for lag in range(1, window + 1)], axis=1)
        minimum = max(1, int(np.ceil(window * 2 / 3)))
        sufficient = stack.notna().sum(axis=1) >= minimum
        features[f"target_mean_{window}"] = stack.mean(axis=1).where(sufficient)
        features[f"target_std_{window}"] = stack.std(axis=1, ddof=0).where(sufficient)
    for variable in WEATHER:
        for lag in (1, 3, 24):
            features[f"{variable}_lag_{lag}"] = past(variable, lag)
    local = index.tz_convert(timezone)
    features["hour"] = local.hour
    features["day"] = local.day
    features["day_of_week"] = local.dayofweek
    features["month"] = local.month
    features["season"] = (local.month % 12) // 3
    features["hour_sin"] = np.sin(2 * np.pi * local.hour / 24)
    features["hour_cos"] = np.cos(2 * np.pi * local.hour / 24)
    features["year_sin"] = np.sin(2 * np.pi * local.dayofyear / 365.25)
    features["year_cos"] = np.cos(2 * np.pi * local.dayofyear / 365.25)
    # Target calendar is known in advance; future pollutant/weather values are not.
    target_local = (index + pd.Timedelta(horizon, unit="h")).tz_convert(timezone)
    features["target_hour_sin"] = np.sin(2 * np.pi * target_local.hour / 24)
    features["target_hour_cos"] = np.cos(2 * np.pi * target_local.hour / 24)
    labels = values[target].shift(-horizon)
    eligible = features[["target_lag_1", "target_lag_24", "target_lag_72"]].notna().all(axis=1)
    return features.replace([np.inf, -np.inf], np.nan), labels, eligible
