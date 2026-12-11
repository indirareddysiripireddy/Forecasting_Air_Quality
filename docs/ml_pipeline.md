# Phase 4 machine-learning pipeline

The pipeline is implemented in `backend/app/ml/`. It uses Pandas, NumPy, scikit-learn, XGBoost, SHAP and Matplotlib. Production data and trained artifacts are local, ignored files under `ml/datasets/` and `ml/saved_models/`; versioned source code stays in the backend package. The frontend now exposes actual metrics, held-out comparisons and explicit research inference; see [local demonstration](demo.md).

## Actual experiment

Real Open-Meteo history was collected for New Delhi in bounded chunks: 2026-09-09 through 2026-12-09, combined with previously ingested current values through 2026-12-10 10:00 UTC. The immutable snapshot has 19,972 long-format rows and 2,219 hourly positions. Pollutant coverage is 100%; temperature, humidity and wind coverage is approximately 80.44%. Missing weather was not invented: preprocessing imputes optional feature gaps using training-only medians and missing indicators. Target labels are never imputed.

The target data is **modelled atmospheric output, not measured station pollution**. The collected snapshot does not prove which historical provider revisions were available at earlier forecast origins. Following the user's direction to proceed with a useful real-data implementation, actual training used explicit `retrospective_research` mode. It uses only earlier valid-time values in features, but cannot claim point-in-time publication/revision validation. Strict mode enforces actual retrieval availability at every historical origin and correctly returns insufficient data for this backfill.

Three algorithms were fitted for PM2.5, PM10 and supported NO₂ at 1, 6, 12, 24, 48 and 72 hours: **54 models in the full experiment**, plus three retained initial verification models. All 57 have real persisted pipelines, metrics and SHAP reports. None is active for operational use. See [actual evaluation report](reports/phase4/README.md), [metrics CSV](reports/phase4/model_metrics.csv) and [full reports](reports/phase4/evaluation_summary.json).

Several long-lead models perform worse than naive baselines, and negative held-out R² values are preserved. These results are a research baseline, not evidence of production forecast accuracy. No scores were altered to make the application appear more capable.

## Collection, cleaning and snapshotting

`collection.py` reuses the real Phase 3 adapters/ingestion service, preserving source attribution, coordinates, payload checksums, units and quality flags. Collection is chunked to at most 31 days per request. Requests outside actual provider capabilities remain explicit failures; the collector does not fill missing history with synthetic values.

`datasets.py` exports a sorted immutable CSV and manifest, registers a PostgreSQL `dataset_versions` record and validates its SHA-256 on every load. Source kind, location, timezone and provider identities are checked against database provenance. Attempts to relabel modelled history as station data fail. Different station/grid series, units, coordinates or averaging semantics cannot be silently merged.

Cleaning parses UTC timestamps, removes duplicate revisions by source identity, invalidates non-finite/negative pollutant values and provider-rejected values, and retains the latest source correction. Missing corrections stay missing rather than reviving an old value. Reindexing inserts empty hourly positions as NaN, never pollutant readings. Non-hourly observations require separately verified aggregation; they are not rounded into invented hourly means. Legitimate high pollution values are retained; training-only IQR analysis flags outliers without automatically deleting them.

Latest-revision strict features are availability-masked. If a later correction obscures an older historically available revision, the current implementation conservatively withholds that feature rather than reconstructing an unverified value. This can reduce strict eligibility; it does not introduce future information.

## Features and chronological evaluation

- Target lags: 1, 3, 6, 12, 24, 48, 72 and 168 hours.
- Shifted target rolling mean/standard deviation: 3, 6, 12 and 24 hours. No centered windows, backfill or interpolation.
- Temperature, humidity and wind lags: 1, 3 and 24 hours; no future realized weather or reanalysis covariates.
- Local-calendar hour, day, weekday, month, coarse seasonal code, cyclical hour/day-of-year and known-in-advance target-hour cycles. The seasonal code is a calendar proxy, not a claim about every Indian regional climate.

Mandatory target lags 1/24/72 must exist; optional feature gaps use an imputer fitted only on the training fold. Linear Regression also uses training-fitted scaling. Random Forest and XGBoost use fixed, seeded parameters. Full pipelines are saved with their preprocessing. Negative raw predictions are clipped to zero consistently during evaluation/inference and recorded; no arbitrary upper concentration clipping is applied.

The default eligibility policy is at least 90 candidate days, 80% target/eligible coverage, 30 training days and 14 validation/test label days. Nominal chronological 70/15/15 allocation is adjusted **before training** to retain those minimum holdout spans and a 72-hour purge on each development boundary. Maximum-horizon label overlap is purged. Exact UTC boundaries and row counts are saved per experiment; no random train/test split is used.

Three expanding chronological folds inside training provide additional walk-forward checks, each with a 72-hour gap and training-only preprocessing. No hyperparameter search uses test labels. Persistence and seasonal-naive forecasts are evaluated on the same rows. Selection is frozen by validation MAE before trained-regressor test scoring. The selected model may have a worse test result than another candidate; test scores do not override selection.

Reports include MAE/RMSE in the target unit, R² (including negative values), sample counts, durations and MAPE only for actual values strictly greater than the predeclared threshold of 1 target-unit. Excluded MAPE counts and undefined reasons are explicit. Constant/insufficient targets produce null R², not a fabricated accuracy score. Comparison exports select complete algorithm groups within one dataset/evaluation-mode cohort.

## Persistence and explainability

Each model version has a trusted artifact directory with:

```text
manifest.json               Identity, source scope, policy, features, hashes, versions, HMAC
pipeline.joblib              Fitted preprocessing plus actual regressor
regressor.ubj                Native XGBoost model, for XGBoost versions
background.npy               Training-only transformed SHAP background
evaluation_report.json       Metrics, splits, folds, EDA and baseline comparison
heldout_predictions.csv      Actual held-out target/prediction pairs
shap_report.json             Actual feature contributions or explicit unavailable status
MODEL_CARD.md                Intended use and limitations
```

SHA-256 and HMAC checks run **before** deserialization, file paths must stay within the configured root, and key training-library versions must match. No model-upload endpoint exists. The optional dedicated signing secret must be configured before training; otherwise a domain-separated key is derived from the private application signing secret. Rotating that secret invalidates old signatures unless trusted artifacts are deliberately re-signed/restored. Keep artifacts and signing configuration in private backups; Git alone does not contain them.

SHAP uses LinearExplainer or interventional TreeExplainer, with a real permutation-explainer fallback for unsupported tree formats. Background rows come only from training. Additivity and finite checks must pass. Contributions explain raw regressor output before documented nonnegative clipping, and never establish physical causation. All real models in this run produced available SHAP reports.

## Inference, operational gates and monitoring

Inference rebuilds the same feature schema from the correct source/station/grid, checks required lags and input freshness, and uses only records retrieved before actual prediction time. Forecasts are persisted as `ml_prediction`, separately from external forecasts, with model version, input values/quality, feature cutoff, issuance, hourly grid origin and valid time. Repeating an identical origin/feature request reuses the saved prediction instead of duplicating it.

Lead hours reference the explicitly returned hourly grid origin; issuance is an actual timestamp, not an invented provider issue time. The default API serves only active operationally eligible models. Research inference requires `experimental=true`. Only trained lead hours are returned: no intermediate hourly curve or confidence band is invented. All-hourly coverage can be trained as additional explicit leads later.

Operational promotion is admin-only and requires strict station-target validation, the full default minimum-data policy and validation improvement over naive benchmarks. Retrospective research models cannot be promoted. No promotion occurred.

Monitoring scores immutable saved forecasts only after matching later data becomes available at the same source/series/time. A score freezes the actual observation revision used at first scoring; repeats do not duplicate it. Target kind remains explicit, so modelled-target errors are not called station errors. Input PSI uses actual training reference frequencies and at least 30 distinct saved hourly origins; missingness is tracked. Until enough future truth/origins exist, metrics/drift remain null with an honest waiting state. No automatic retraining, promotion or claimed improvement occurs.

## Predicted AQI gate

`backend/app/forecasting/aqi.py` implements a conservative versioned 24-hour subset from [CPCB Table 3.11](https://airquality.cpcb.gov.in/ccr_docs/FINAL-REPORT_AQI_.pdf). It requires compatible verified interval averages, common spatial support, at least three supported pollutants including PM, and a complete consecutive 24-hour concentration window. It uses the maximum valid sub-index. Unsupported gas exceptions, severe-range extrapolation and unverified rounding are withheld rather than guessed. This intentionally stricter subset is not claimed as a complete current official CPCB engine.

The actual grid targets are instantaneous/provider samples, not verified hourly means; sparse evaluated lead hours also do not establish complete future averaging windows. Therefore **actual ML AQI remains null**, with a reason. A utility test using exact published breakpoints verifies the eligible mathematical path; no synthetic AQI is served in production.

## Commands

Run from the repository root with PostgreSQL configured:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
$env:PYTHONPATH = 'backend'

# Optional real historical collection; respects provider capabilities.
.\.venv\Scripts\python.exe -m app.ml.cli collect --location-id 2182beeb-216e-4664-9610-bfd1854fcd09 --days 92

# Explicitly preserve modelled target identity.
.\.venv\Scripts\python.exe -m app.ml.cli export --location-id 2182beeb-216e-4664-9610-bfd1854fcd09 --kind modelled_estimate --air-source open_meteo_air_quality

# Existing frozen dataset in this workspace:
.\.venv\Scripts\python.exe -m app.ml.cli train --dataset-id d2f4a0a9-c36f-45a1-bf64-50585f536800 --target pm25 --target pm10 --target no2 --mode retrospective_research
.\.venv\Scripts\python.exe -m app.ml.cli predict --location-id 2182beeb-216e-4664-9610-bfd1854fcd09 --target pm25 --horizon 24 --experimental
.\.venv\Scripts\python.exe -m app.ml.cli report
```

Other databases receive their own IDs. Export prints the dataset UUID. Strict mode is the default when `--mode` is omitted and currently reports insufficient point-in-time history. Training reuses an identical existing verified experiment rather than duplicating fits. An unavailable/tampered snapshot or artifact is reported honestly. Use `--horizon` repeatedly for explicit lead selection; default leads are 1/6/12/24/48/72.

```powershell
# Actual selected PM2.5 +24h model from this experiment:
.\.venv\Scripts\python.exe -m app.ml.cli monitor --model-version ca8a798d32e5a9f8124a-random_forest

# Process a queued admin training job outside the API; no loop was left running.
.\.venv\Scripts\python.exe -m app.ml.worker --once

.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

## APIs

All routes use `/api/v1`; running OpenAPI/Swagger is authoritative.

| Method/path | Contract |
|---|---|
| GET `/forecast/model` | Location, pollutant, exact lead, optional model version and experimental opt-in; unavailable rather than external fallback |
| POST `/predictions` | Location, targets, evaluated leads and experimental opt-in; returns genuine points, explicit unsupported scopes and gated AQI |
| GET `/models` | Registry plus source/evaluation mode, operational eligibility and validation selection |
| GET `/models/metrics` | Filterable/paginated actual metrics with dataset, target, lead and mode |
| GET `/models/{version}/report` | Verified evaluation report and naive comparisons |
| GET `/models/{version}/predictions` | Immutable held-out pairs, explicitly `heldout_backtest`; bounded offset pagination |
| GET `/models/{version}/explanations` | Actual held-out SHAP or saved-prediction SHAP with forecast_record_id |
| GET `/models/{version}/monitoring` | Latest genuine monitoring summary or unavailable state |
| POST `/admin/training-jobs` | Admin plus Idempotency-Key; enqueues validated training configuration |
| GET `/admin/training-runs` | Admin experiment status |
| PATCH `/admin/models/{version}` | Admin activation gate or retirement; research promotion rejected |

Example research forecast:

<http://127.0.0.1:8000/api/v1/forecast/model?location_id=2182beeb-216e-4664-9610-bfd1854fcd09&pollutant=pm25&horizon_hours=24&experimental=true>

The existing `/forecast/hourly` remains third-party atmospheric forecasting. It is not silently replaced with ML. No LSTM, frontend or Phase 5 feature was started; LSTM remains optional after stronger data/validation evidence.

## Phase 8 packaging

Images contain source/dependencies only, not private datasets or trained models. Dataset/model named volumes are writable by the non-root ML worker and read-only in the API. Fresh installations must collect/export/train real data; existing Windows metadata paths/signing keys are not implicitly migrated. Use the [deployment commands](deployment.md#model-collection-training-and-persistence). Phase 8 does not claim new production training metrics or operational promotion.
