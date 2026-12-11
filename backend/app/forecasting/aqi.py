"""Conservative, versioned CPCB 24-hour subset; unsupported rules stay unavailable.

Authority: CPCB FINAL-REPORT_AQI_, Table 3.11 (PDF page 36).
No unverified severe-range extrapolation, gas exception or rounding rule is invented.
"""

import math

AUTHORITY = "https://airquality.cpcb.gov.in/ccr_docs/FINAL-REPORT_AQI_.pdf"
PROFILE = "CPCB_2014_TABLE_3_11_24H_CONSERVATIVE_V1"
INDEX_BANDS = ((0, 50), (51, 100), (101, 200), (201, 300), (301, 400))
BANDS = {
    "pm25": ((0, 30), (31, 60), (61, 90), (91, 120), (121, 250)),
    "pm10": ((0, 50), (51, 100), (101, 250), (251, 350), (351, 430)),
    "no2": ((0, 40), (41, 80), (81, 180), (181, 280), (281, 400)),
    "so2": ((0, 40), (41, 80), (81, 380), (381, 800), (801, 1600)),
    "nh3": ((0, 200), (201, 400), (401, 800), (801, 1200), (1201, 1800)),
    "pb": ((0, 0.5), (0.6, 1), (1.1, 2), (2.1, 3), (3.1, 3.5)),
}
CATEGORIES = ("Good", "Satisfactory", "Moderate", "Poor", "Very Poor")


def unavailable(reason):
    return {
        "status": "unavailable",
        "value": None,
        "category": None,
        "reason": reason,
        "standard": "CPCB_NAQI",
        "profile": PROFILE,
        "authority_url": AUTHORITY,
        "sub_indices": {},
    }


def calculate_predicted_aqi(
    hourly, *, timestamp_semantics, same_spatial_support, kind="ml_prediction"
):
    import numpy as np
    import pandas as pd

    if timestamp_semantics != "interval_average":
        return unavailable("VERIFIED_HOURLY_AVERAGING_REQUIRED")
    if not same_spatial_support:
        return unavailable("SPATIAL_SUPPORT_MISMATCH")
    if any(column not in BANDS for column in hourly.columns):
        return unavailable("REQUIRED_POLLUTANT_RULES_NOT_VERIFIED")
    if not {"pm25", "pm10"}.intersection(hourly.columns) or len(hourly.columns) < 3:
        return unavailable("AT_LEAST_THREE_POLLUTANTS_INCLUDING_PM_REQUIRED")
    if (
        not isinstance(hourly.index, pd.DatetimeIndex)
        or hourly.index.tz is None
        or len(hourly) != 24
        or not hourly.index.is_unique
    ):
        return unavailable("COMPLETE_HOURLY_24H_WINDOW_REQUIRED")
    if (
        not hourly.index.equals(pd.date_range(hourly.index[0], periods=24, freq="h"))
        or hourly.isna().any().any()
    ):
        return unavailable("COMPLETE_HOURLY_24H_WINDOW_REQUIRED")
    # Validate every input before aggregation: an invalid hourly sample must not
    # disappear inside an otherwise plausible daily mean.
    try:
        values = hourly.to_numpy(dtype=float)
    except (TypeError, ValueError):
        return unavailable("INVALID_CONCENTRATION")
    if not np.isfinite(values).all() or (values < 0).any():
        return unavailable("INVALID_CONCENTRATION")
    sub = {}
    for pollutant in hourly:
        concentration = float(hourly[pollutant].mean())
        if not math.isfinite(concentration) or concentration < 0:
            return unavailable("INVALID_CONCENTRATION")
        # Official rounding/truncation was not established for arbitrary fractional
        # means. Accept only exact published-grid concentrations, without guessing.
        precision = 1 if pollutant == "pb" else 0
        if not math.isclose(concentration, round(concentration, precision), abs_tol=1e-9):
            return unavailable("CONCENTRATION_ROUNDING_RULE_NOT_VERIFIED")
        for position, (low, high) in enumerate(BANDS[pollutant]):
            if low <= concentration <= high:
                ilo, ihi = INDEX_BANDS[position]
                sub[pollutant] = (ihi - ilo) / (high - low) * (concentration - low) + ilo
                break
        else:
            return unavailable("OUTSIDE_VERIFIED_FINITE_BREAKPOINTS")
    dominant = max(sub, key=sub.get)
    # Do not invent an official integer-rounding convention for fractional indices.
    index = sub[dominant]
    if not math.isclose(index, round(index), abs_tol=1e-9):
        return unavailable("INDEX_ROUNDING_RULE_NOT_VERIFIED")
    value = int(round(index))
    category = next(CATEGORIES[i] for i, (_, hi) in enumerate(INDEX_BANDS) if value <= hi)
    return {
        "status": "available",
        "value": value,
        "category": category,
        "reason": None,
        "dominant_pollutant": dominant,
        "sub_indices": sub,
        "standard": "CPCB_NAQI",
        "profile": PROFILE,
        "authority_url": AUTHORITY,
        "kind": kind,
        "limitations": [
            "Conservative verified 24-hour subset; not an official published CPCB observation.",
            "Unsupported gas/severe/rounding cases are withheld, never approximated.",
        ],
    }
