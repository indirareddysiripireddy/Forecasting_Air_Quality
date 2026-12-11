# Phase 4 actual research evaluation

**Real trained models against Open-Meteo/CAMS modelled concentrations. These are not station-ground-truth accuracy scores.**

Registered model versions: 57. Latest comparable scope models: 54 across 18 target/lead scopes. Active operational models: 0.

The three initial verification models are preserved alongside the full experiment. Default operational inference remains unavailable. Research inference requires explicit experimental opt-in.

## Validation-selected models

MAE values are in the pollutant concentration unit. The baseline below is also selected by validation, never by its test score.

| Target | Lead (h) | Validation-selected model | Validation MAE | Test MAE | Selected naive baseline test MAE | Test R² | Beats naive on validation |
|---|---:|---|---:|---:|---:|---:|---|
| no2 | 1 | xgboost | 7.349 | 10.043 | 13.014 | 0.751 | True |
| no2 | 6 | xgboost | 14.899 | 18.335 | 30.153 | 0.274 | True |
| no2 | 12 | random_forest | 15.670 | 15.732 | 33.843 | 0.466 | True |
| no2 | 24 | random_forest | 16.285 | 19.697 | 16.149 | 0.173 | True |
| no2 | 48 | random_forest | 16.864 | 20.058 | 18.119 | 0.271 | True |
| no2 | 72 | random_forest | 16.030 | 20.476 | 20.972 | 0.269 | True |
| pm10 | 1 | random_forest | 19.640 | 17.544 | 20.616 | 0.834 | True |
| pm10 | 6 | linear_regression | 50.052 | 52.234 | 44.942 | -0.351 | False |
| pm10 | 12 | xgboost | 57.258 | 78.423 | 47.283 | -1.509 | False |
| pm10 | 24 | random_forest | 46.032 | 60.950 | 33.620 | -0.533 | True |
| pm10 | 48 | xgboost | 80.090 | 81.289 | 47.204 | -2.064 | False |
| pm10 | 72 | xgboost | 70.903 | 84.651 | 53.844 | -1.969 | False |
| pm25 | 1 | linear_regression | 14.138 | 28.667 | 20.627 | 0.658 | True |
| pm25 | 6 | xgboost | 32.783 | 53.330 | 44.841 | -0.213 | True |
| pm25 | 12 | random_forest | 35.831 | 54.801 | 47.141 | -0.328 | True |
| pm25 | 24 | random_forest | 35.144 | 47.626 | 32.922 | -0.030 | True |
| pm25 | 48 | xgboost | 36.961 | 54.505 | 46.753 | -0.151 | True |
| pm25 | 72 | linear_regression | 34.511 | 91.319 | 52.587 | -1.940 | True |

## Evidence and limitations

See [all model metrics](model_metrics.csv) and [complete reports](evaluation_summary.json) for actual fold/split counts, naive baselines, MAE/RMSE/R², valid MAPE subsets, missingness, outlier analysis, training times and versions. No test score was used to change the selected algorithm.

Training-only preprocessing, causal lags/shifted rolling windows and 72-hour purge gaps are enforced. Each validation/test label span is at least 14 days. Research mode uses past valid-time values but cannot establish historical provider publication/revision availability. Weather missing values are imputed from training-only statistics; target labels are never imputed.

This roughly three-month, one-location modelled-data study does not establish annual/seasonal generalization or measured air-pollution forecasting skill. The default API has no eligible active operational model. CPCB AQI is withheld for these instantaneous grid targets; confidence intervals and individual health risk are not claimed.

## Representative actual PM2.5 +24h figures

![Training EDA](training_eda.png)

![Training correlations](training_correlations.png)

![Held-out predictions](heldout_predictions.png)

![Validation model comparison](model_comparison.png)
