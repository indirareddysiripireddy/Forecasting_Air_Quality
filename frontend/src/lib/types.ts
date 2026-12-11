import type { components } from "./generated/schema";
type Schema<K extends keyof components["schemas"]> = Required<
  components["schemas"][K]
>;
export type Kind = "station_observation" | "modelled_estimate";
export type Pollutant = "pm25" | "pm10" | "no2" | "so2" | "co" | "o3";
export type Meta = Schema<"Meta">;
export interface Envelope<T> {
  data: T;
  meta: Meta;
}
export type Location = Schema<"LocationRead">;
export type Candidate = Schema<"LocationCandidate">;
export type Provenance = Schema<"Provenance">;
export type Measurement = Schema<"MeasurementRead">;
export type Current = Schema<"CurrentRead">;
export type Station = Schema<"StationRead">;
export type ExternalForecast = Schema<"ExternalForecastRead">;
export type Prediction = Schema<"PredictionRead">;
export type Model = Schema<"ModelRead">;
export type Metric = Schema<"EvaluationRead">;
export type Backtest = Schema<"BacktestRead">;
export type Provider = Schema<"ProviderRead">;
export type User = Schema<"UserRead">;
export type Preferences = Schema<"UserPreferenceRead">;
export type PreferenceWrite = Schema<"PreferenceUpdate">;
export type Alert = Schema<"AlertRead">;
export type AlertWrite = Schema<"AlertWrite">;
export type AlertEvent = Schema<"AlertEventRead">;
export type EvaluationBatch = Schema<"EvaluationBatch">;
export type Job = Schema<"JobRead">;
export type RefreshBatch = Schema<"RefreshBatch">;
export type PublicJob = Schema<"PublicJobRead">;
export type SystemStatus = Schema<"SystemStatus">;
export type Ingestion = Schema<"IngestionRead">;
export type MapConfig = Schema<"MapConfig">;
export type Audit = Schema<"AuditRead">;
export type TrainingWrite = Schema<"TrainingRequest">;
export type IngestionWrite = Schema<"IngestionRequest">;
export type TrainingRun = Schema<"TrainingRunRead">;
