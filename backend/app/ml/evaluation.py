import math

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from app.ml.policy import MLUnavailable


def metrics(actual, predicted, *, mape_min_actual=1.0):
    actual, predicted = np.asarray(actual, dtype=float), np.asarray(predicted, dtype=float)
    if (
        len(actual) != len(predicted)
        or not len(actual)
        or not np.isfinite(actual).all()
        or not np.isfinite(predicted).all()
    ):
        raise ValueError("Metrics require aligned finite actual/predicted values")
    mask = actual > mape_min_actual
    r2 = float(r2_score(actual, predicted)) if len(actual) > 1 and np.ptp(actual) > 0 else None
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "rmse": float(np.sqrt(mean_squared_error(actual, predicted))),
        "r2": r2,
        "r2_undefined_reason": None if r2 is not None else "CONSTANT_OR_INSUFFICIENT_TARGET",
        "mape": float(np.mean(np.abs((actual[mask] - predicted[mask]) / actual[mask])) * 100)
        if mask.any()
        else None,
        "mape_undefined_reason": None if mask.any() else "NO_ACTUAL_ABOVE_PREDECLARED_THRESHOLD",
        "mape_min_actual": mape_min_actual,
        "mape_n_samples": int(mask.sum()),
        "mape_excluded_count": int((~mask).sum()),
        "n_samples": len(actual),
    }


def split_chronologically(features, labels, eligible, policy, max_horizon=72):
    index = features.index
    if len(index) < policy.min_history_days * 24:
        raise MLUnavailable(
            "INSUFFICIENT_TRAINING_DATA",
            "At least 90 candidate days of hourly history are required",
        )
    end = index.max() + pd.Timedelta(1, unit="h")
    holdout = max(math.ceil(len(index) * 0.15), policy.min_holdout_days * 24)
    gap = max(policy.purge_hours, max_horizon)
    test_start = end - pd.Timedelta(holdout + max_horizon, unit="h")
    val_start = test_start - pd.Timedelta(holdout + gap, unit="h")
    train_end = val_start - pd.Timedelta(gap, unit="h")
    usable = eligible & labels.notna()
    subsets = {
        "train": usable & (index < train_end),
        "validation": usable
        & (index >= val_start)
        & (index < test_start - pd.Timedelta(gap, unit="h")),
        "test": usable & (index >= test_start),
    }
    result = {name: np.flatnonzero(mask) for name, mask in subsets.items()}
    for name, positions in result.items():
        minimum = policy.min_train_days if name == "train" else policy.min_holdout_days
        if len(positions) < minimum * 24 * policy.min_coverage:
            raise MLUnavailable(
                "INSUFFICIENT_TRAINING_DATA",
                f"{name} lacks enough eligible hourly labels",
                {"split": name, "rows": len(positions)},
            )
        span = (index[positions[-1]] - index[positions[0]]).total_seconds() / 3600 + 1
        if span < minimum * 24 or len(positions) / span < policy.min_coverage:
            raise MLUnavailable(
                "INSUFFICIENT_TRAINING_DATA", f"{name} coverage/span fails the frozen policy"
            )
    return result, {
        "train_end_exclusive": train_end.isoformat(),
        "validation_start": val_start.isoformat(),
        "test_start": test_start.isoformat(),
        "end_exclusive": end.isoformat(),
        "purge_hours": gap,
        "holdout_candidate_hours": holdout,
        "policy": "chronological_70_15_15_subject_to_fixed_minimum_holdout_and_horizon_purge",
    }


def describe_eda(values, target, train_index):
    train = values.reindex(train_index)
    finite = train[target].dropna()
    q1, q3 = finite.quantile([0.25, 0.75])
    iqr = q3 - q1
    outlier = (finite < q1 - 1.5 * iqr) | (finite > q3 + 1.5 * iqr)

    def finite_or_none(value):
        return float(value) if pd.notna(value) and np.isfinite(value) else None

    return {
        "scope": "training_partition_only",
        "target": target,
        "summary": {str(k): finite_or_none(v) for k, v in finite.describe().items()},
        "missing_fraction": {str(c): float(train[c].isna().mean()) for c in train},
        "outlier_analysis": {
            "method": "training_IQR_1.5",
            "flagged_count": int(outlier.sum()),
            "removed_count": 0,
            "lower": float(q1 - 1.5 * iqr),
            "upper": float(q3 + 1.5 * iqr),
        },
        "correlations": {
            str(k): finite_or_none(v) for k, v in train.corr(numeric_only=True)[target].items()
        },
        "limitations": [
            "Correlation is descriptive, not causal.",
            "No legitimate pollution spike is automatically deleted.",
        ],
    }
