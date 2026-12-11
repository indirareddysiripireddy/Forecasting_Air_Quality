# Scientific methodology

Phase 4 implementation and actual experimental results are documented in [ml_pipeline.md](ml_pipeline.md) and [the evaluation report](reports/phase4/README.md). Research and strict availability modes are distinct; the real modelled-history run is explicitly retrospective and not operationally promoted. Exact splits use fixed minimum holdout spans plus horizon purging. The original design below remains the scientific baseline.

## Research scope

Forecast hourly PM2.5 and PM10 for supported Indian locations at 1, 6, 12, 24, 48 and 72 hours. Other targets require sufficient verified history. Predict concentrations first; compute AQI only when compatible inputs and averaging windows exist. Initial experiments are location-specific, with explicit generalization limitations. Never call a model trained on atmospheric model output a model evaluated against measured station ground truth.

## Data pipeline

1. Acquire authorized pollutant histories and weather products with a versioned source manifest, checksums, station/grid metadata, units and retrieval timestamps.
2. Normalize UTC periods and units. Resolve duplicates by source identity/revision. Reject impossible or unparseable values; flag unusual spikes for review without automatically deleting real pollution episodes. Preserve raw evidence and quality flags.
3. Align hourly bins by station and source. Report completeness, longest gaps, sample counts and exclusions. Do not create a city series by silently mixing stations. Weather alignment records distance, grid support and any temporal aggregation.
4. Explore distributions, seasonality, missingness, autocorrelation and descriptive weather correlations using training data for modeling choices. No causal attribution from correlation or SHAP.
5. Create features using only information available at each forecast origin. Candidate features: pollutant lags 1/3/6/12/24/48/72 hours, shifted rolling mean/std 3/6/12/24 hours, cyclical hour/day-of-year, day-of-week/month, historical weather and legitimately available weather forecasts. Local calendar features use the location timezone; stored timestamps remain UTC.
6. Fit preprocessing only on the training fold, including imputation/scaling. Short-gap imputation, if adopted, is causal and flagged; never fill validation/test targets. No backward fill, centered rolling windows or interpolation across a split. Rows lacking required target or minimum history are excluded with counts.
7. Version and freeze the dataset, origin timestamps, feature definitions, splits and target transformations before model selection.

Historical weather reanalysis is not equivalent to an archived operational forecast. Future weather covariates require archived forecast vintages with `available_at <= origin`; if unavailable, use lagged weather or a separately labelled retrospective experiment excluded from operational performance claims. Finalized observations can also arrive after valid time; apply availability-aware cutoffs and disclose missing historical publication timestamps.

## Splits, models and metrics

Chronological initial split: earliest 70% training, next 15% validation, final 15% untouched test, subject to sufficient seasonal coverage. No shuffled split. Rolling-origin validation within development data assesses robustness. Purge boundary rows whose target timestamps cross into the next split; gap covers at least the maximum 72-hour forecast horizon. At every origin, fit/features must respect availability time; expanding history may contain earlier observed test values only in explicitly documented rolling operational evaluation, never future labels.

Start with persistence and seasonal-naive benchmarks, then Linear Regression, Random Forest Regressor and XGBoost. Train direct horizon-specific regressors first; document whether intermediate hourly steps use separate targets. API hourly curves require evaluated models for each displayed lead hour; do not interpolate six isolated horizon predictions into claimed hourly forecasts. Optional LSTM follows validated baselines, adequate sequence volume and a justified comparison budget.

Eligibility initially requires at least 90 days of hourly candidate history per location/target, at least 80% usable hourly coverage and at least 14 days each of validation and test labels after feature generation/purging. These are operational starting gates, not proof of seasonal generalization; annual claims require annual coverage. Tune these gates transparently with dataset evidence before training, not to favor a result. Any unsupported location/target/horizon remains unavailable.

For errors e_i = prediction_i - actual_i:

- MAE = mean(|e_i|), in the target unit.
- RMSE = sqrt(mean(e_i²)), in the target unit.
- R² = 1 - sum(e_i²)/sum((actual_i - mean(actual))²); return null with a reason for constant targets or insufficient samples.
- MAPE = 100 × mean(|e_i / actual_i|) only on a documented subset with actual above a predeclared positive threshold. Report excluded counts and never use it as the primary pollutant score near zero.

Report each metric by target, location, lead hour, split, sample count and evaluation period. Compare only identical dataset versions and held-out timestamps. Select on validation MAE plus robustness, inference cost and benchmark improvement. Test once after selection; never choose the winner by repeated test inspection. If no model improves appropriately on naive baselines, report that outcome and keep promotion blocked. Measure training time and record dependency versions, hyperparameters, seed and Git revision.

## AQI engine

Authority: [CPCB calculation guidance](https://www.airquality.cpcb.gov.in/ccr_docs/How_AQI_Calculated.pdf) and [CPCB National AQI report](https://cpcb.gov.in/displaypdf.php?id=bmF0aW9uYWwtYWlyLXF1YWxpdHktaW5kZXgvRklOQUwtUkVQT1JUX0FRSV8ucGRm). Source retrieval and full-rule transcription are an explicit implementation gate; one guidance PDF could not be opened by the research tool in Phase 1. Do not ship a reconstructed breakpoint table from memory.

For eligible concentration C_p between concentration breakpoints B_low and B_high, sub-index I_p = ((I_high - I_low)/(B_high - B_low)) × (C_p - B_low) + I_low. Overall AQI is max(I_p), not the average of concentrations or indices. The pollutant supplying the maximum is dominant; retain ties in details.

Indian categories: Good 0–50, Satisfactory 51–100, Moderate 101–200, Poor 201–300, Very Poor 301–400, Severe 401–500. Pollutants are PM2.5, PM10, NO2, SO2, CO, O3, NH3 and Pb. Most use 24-hour concentration windows; CO and O3 use the relevant 8-hour rules, with special high-concentration handling verified from the full standard. Canonical CO units are mg/m³; other AQI pollutants use µg/m³.

CPCB guidance requires at least three valid pollutant sub-indices including PM2.5 or PM10 and at least 16 hourly values for applicable 24-hour sub-indices. Verify exact 8-hour completeness, rounding/truncation, boundary inclusion, exceptional O3/CO handling and above-range behavior against official rules before implementation. Encode all breakpoints and these rules as a versioned standard with authority URL and checksum. Current quality-control guidance must also be verified; do not apply speculative caps or discard extremes based on news reports.

If only PM2.5 and PM10 predictions exist, display pollutant forecasts/sub-indices with explicit limitations; overall CPCB AQI remains unavailable. Predicted AQI may combine compatible preceding observed concentrations with future predictions to complete a rolling window, retaining each input's provenance, origin and completeness. Never combine unrelated forecasts, standards or stations. Modelled estimates can yield a clearly labelled derived estimate, never an official observed AQI. Do not use an upstream European/US index as Indian AQI.

Required AQI tests later: exact published breakpoints, rounding, missing PM, fewer than three pollutants, insufficient hours, unit conversion, ties, extreme/out-of-range values and partial forecast windows. Use officially published worked examples as reference evidence, not fabricated live readings.

## Uncertainty, explanations and monitoring

Start with no intervals. Introduce chronological calibration/conformal residual methods only after a separate calibration period; assess empirical coverage and width by lead hour and location. Label them prediction intervals with method/level. Do not attach an arbitrary percentage band, imply independence across hourly steps, or derive AQI interval bounds from marginal pollutant intervals without validation.

For supported models, SHAP uses a training-only background sample and the actual saved preprocessing/feature schema. Contributions explain model output rather than physical causation. Persist version, input timestamp, base value, contribution values and limitations. If unsupported, display unavailable.

Score immutable forecast vintages against later accepted observations at the same support/time; never evaluate revised forecasts retrospectively as original predictions. Monitor delayed MAE/RMSE, input coverage, drift and station/source changes. Retraining creates a new version, passes evaluation and human/admin promotion gates, and supports rollback. No automatic claim of improvement.

Health guidance is a sourced category lookup, reviewed before release. It is informational, not diagnostic or an estimate of an individual's medical risk. Forecast advisories inherit forecast uncertainty. Seasonal and correlation insights carry coverage and descriptive limitations.

## Implemented methodology and demonstration boundary

The chronological concentration pipeline, real historical research experiment, preprocessing/model persistence, evaluation/backtests, SHAP, inference and monitoring are implemented in `backend/app/ml/`; use the [actual pipeline report and commands](ml_pipeline.md) for executed work. The preceding planning criteria are not a claim that every operational acceptance criterion is satisfied. Existing 57 models and 684 split metrics are research evidence against modelled targets; station-ground-truth and point-in-time operational validation remain pending.

Phase 8 packages these services without retraining or inventing metrics. A fresh database correctly reports no model until a real eligible snapshot is collected/exported/trained. Follow [local training and artifact instructions](deployment.md#model-collection-training-and-persistence). Retrospective research is explicit; strict mode does not bypass publication-availability requirements. Complete official AQI remains unavailable; [implemented conservative AQI rules](aqi.md) describe the supported subset and withheld cases precisely.
