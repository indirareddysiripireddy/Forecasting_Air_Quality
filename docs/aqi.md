# AQI calculation, eligibility and honest unavailable states

AeroSense predicts pollutant concentrations first. It does not convert an instantaneous PM2.5 reading or a provider's European/US AQI into an official Indian AQI. Current real data is primarily Open-Meteo grid/model output. The dashboard leaves AQI null; no category or personalised health advice is invented.

## Implemented conservative calculation

Code: `backend/app/forecasting/aqi.py`. Versioned profile: `CPCB_2014_TABLE_3_11_24H_CONSERVATIVE_V1`. Reference: [CPCB national AQI report, Table 3.11](https://airquality.cpcb.gov.in/ccr_docs/FINAL-REPORT_AQI_.pdf). This is a restricted implementation of verified finite breakpoints, not the complete official operational methodology or an official station publication.

For a verified concentration C in a supported band's bounds [C_low,C_high], the sub-index is:

`I = (I_high - I_low) / (C_high - C_low) * (C - C_low) + I_low`.

The derived index is the largest eligible sub-index; the dominant pollutant is retained. Implemented index bands are 0–50, 51–100, 101–200, 201–300 and 301–400, labelled Good, Satisfactory, Moderate, Poor and Very Poor. Severe-range extrapolation is withheld. Supported finite 24-hour concentration rules exist for PM2.5, PM10, NO2, SO2, NH3 and Pb; unsupported CO/O3 exception/8-hour logic is not guessed.

The current conservative calculator requires:

- Verified `interval_average` timestamp semantics and common spatial support.
- At least three supported pollutants, including PM2.5 or PM10.
- A complete timezone-aware, unique, ordered, continuous 24-hour hourly window for every required concentration, without missing values.
- Every hourly concentration finite, numeric and nonnegative before aggregation. A valid-looking daily mean cannot hide an invalid hour.
- Concentration means exactly on the supported published precision grid (integer except one decimal for Pb), a finite supported breakpoint range, and an integral resulting dominant index. Unverified concentration/index rounding is withheld.

These completeness restrictions are deliberately stricter than a broader future official implementation. They do not claim to implement every completeness exception, gas rule, severe case, rounding convention or current operational quality requirement. The function returns structured `unavailable` reasons rather than an approximation when any condition fails.

## Provenance and prediction windows

All measurements retain source kind, coordinates/spatial series, original sample and retrieval timestamps, units and quality. Unknown averaging remains unknown. Provider-rejected or unknown quality flags are withheld consistently in measurements, alerts and ML cleaning; raw evidence remains stored.

Prediction batches combine only compatible causal preceding values and actual predicted points when the complete verified window can be established. Inputs available after the feature cutoff are excluded. Unrelated grids/stations, standards or model origins must not be merged. A derived prediction retains `ml_prediction` provenance and is never labelled an observed CPCB index.

Open-Meteo hourly pollutant values have instantaneous/provider sample semantics, so they fail the verified hourly-average requirement. Predicting only PM2.5/PM10 also fails the three-pollutant rule. Missing trained leads are not interpolated to manufacture a 24-hour prediction window.

## Alerts and health advisory

Saving an AQI alert creates a rule and conservative profile metadata only. The evaluator requires an eligible fresh index pair before claiming a crossing; without it, the rule reports waiting and event history remains genuinely empty. Persisted in-app events are separate from unavailable external email/push delivery. Generic official health-information links do not become individual medical advice.

## Verification and future work

The backend suite tests published finite breakpoints, complete windows, missing hours/pollutants, mixed support, unsupported gas/severe/rounding cases, invalid/non-finite hours and withheld results. [Actual test results](testing.md) are retained. Before offering a complete official AQI service, verify all authoritative rules and worked examples, station measurement coverage, pollutant averaging/precision, quality standards and version/checksum provenance. Do not treat this local demonstration as that completed validation.
