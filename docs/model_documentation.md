# Model artifact and model card contract

Phase 4 actually trained 54 research models across three algorithms, three pollutants and six leads, plus three initial verification models. Pipelines, native XGBoost models, real metrics and SHAP reports exist locally. None is active for operational use. See [actual evaluation](reports/phase4/README.md) and [pipeline operations](ml_pipeline.md). These modelled-history experiments are not station-ground-truth validation.

Every future artifact must include a machine-readable manifest plus a human-readable model card:

- Model version, algorithm, target/unit, location/station/grid scope and supported lead hours.
- Dataset version/checksum, source kinds/licenses, accepted/excluded row counts, period and coverage.
- Feature schema/version and exact availability-aware transformations.
- Chronological train/validation/test boundaries, purging gap and rolling-origin protocol.
- Hyperparameters, seed, code revision, Python/library lock hash and training duration.
- Validation/test metrics with units, sample counts and naive baseline comparison.
- Saved preprocessing/model URI, SHA-256 checksum and trusted creation identity.
- Uncertainty calibration method/period and observed coverage, or explicitly no interval support.
- SHAP support, background provenance and explanation limitations.
- Intended use, station generalization/seasonality limits, known biases and failure modes.
- Status, promotion reviewer/time, monitoring thresholds and rollback predecessor.

Only load trusted internally produced serialized artifacts; a user-supplied pickle/joblib file is executable content and is not accepted. Verify checksum and schema at load time. Cache immutable artifacts by version. Loading failure returns explicit model unavailable and emits a redacted operational event. Never replace an ML model failure with an external forecast under the same label.

Dataset snapshots and models are ignored by Git; manifests and reproducible experiment configuration can be committed without sensitive payloads. Large private artifacts belong in controlled storage in production. Optional LSTM and international training are later research decisions.
