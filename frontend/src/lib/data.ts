import type { Measurement, Metric, Model } from "./types";
export const pollutants = [
  { code: "pm25", label: "PM2.5", name: "Fine particulate matter" },
  { code: "pm10", label: "PM10", name: "Coarse particulate matter" },
  { code: "no2", label: "NO₂", name: "Nitrogen dioxide" },
  { code: "so2", label: "SO₂", name: "Sulphur dioxide" },
  { code: "co", label: "CO", name: "Carbon monoxide" },
  { code: "o3", label: "O₃", name: "Ground-level ozone" },
] as const;
export const kindLabel = (kind: string) =>
  ({
    station_observation: "Station observation",
    modelled_estimate: "Modelled estimate",
    external_forecast: "External forecast",
    ml_prediction: "Research ML prediction",
  })[kind] ?? kind.replaceAll("_", " ");
export const number = (n: number | null | undefined, digits = 1) =>
  n == null || !Number.isFinite(n)
    ? "—"
    : new Intl.NumberFormat("en-IN", { maximumFractionDigits: digits }).format(
        n,
      );
export const time = (
  value: string | undefined | null,
  timezone = "Asia/Kolkata",
) =>
  value
    ? new Intl.DateTimeFormat("en-IN", {
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
        timeZone: timezone,
      }).format(new Date(value))
    : "Not available";
export function latest(rows: Measurement[], code: string) {
  return rows
    .filter((x) => x.variable === code)
    .sort((a, b) => b.observed_at.localeCompare(a.observed_at))[0];
}
export interface ChartPoint {
  at: string;
  value: number | null;
  actual?: number | null;
  predicted?: number | null;
  count?: number;
}
export function seriesKey(row: Measurement) {
  const p = row.provenance;
  return `${p.source_name} [${p.source_id}] / ${p.station_id ?? `grid ${p.coordinates.latitude},${p.coordinates.longitude}`} / ${row.unit} / ${row.timestamp_semantics}`;
}
export function measurementPoints(rows: Measurement[]): ChartPoint[] {
  const ordered = rows
    .map((r) => ({ at: r.observed_at, value: r.value }))
    .sort((a, b) => a.at.localeCompare(b.at));
  const result: ChartPoint[] = [];
  ordered.forEach((row, index) => {
    const previous = ordered[index - 1];
    if (previous && Date.parse(row.at) - Date.parse(previous.at) > 5400000)
      result.push({
        at: new Date(Date.parse(previous.at) + 3600000).toISOString(),
        value: null,
      });
    result.push(row);
  });
  return result;
}
// Aggregations describe available samples, never a complete day or an AQI.
export function aggregate(
  rows: ChartPoint[],
  interval: "hour" | "day" | "week" | "month",
  timezone: string,
): ChartPoint[] {
  if (interval === "hour")
    return [...rows].sort((a, b) => a.at.localeCompare(b.at));
  const groups = new Map<string, number[]>();
  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: timezone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  for (const row of rows) {
    const parts = formatter.formatToParts(new Date(row.at));
    const p = Object.fromEntries(parts.map((x) => [x.type, x.value]));
    let key =
      interval === "month"
        ? `${p.year}-${p.month}`
        : `${p.year}-${p.month}-${p.day}`;
    if (interval === "week") {
      const d = new Date(`${key}T00:00:00Z`);
      d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
      key = d.toISOString().slice(0, 10);
    }
    if (!groups.has(key)) groups.set(key, []);
    if (row.value !== null && Number.isFinite(row.value))
      groups.get(key)!.push(row.value);
  }
  return [...groups]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([at, values]) => ({
      at,
      value: values.length
        ? values.reduce((a, b) => a + b, 0) / values.length
        : null,
      count: values.length,
    }));
}
export function safeCsvCell(value: unknown) {
  const s = String(value ?? "");
  const escaped = /^[\s]*[=+@-]/.test(s) ? `'${s}` : s;
  return `"${escaped.replaceAll('"', '""')}"`;
}
export function historyCsv(rows: Measurement[]): string {
  const columns = [
    "observed_at",
    "value",
    "unit",
    "kind",
    "source",
    "retrieved_at",
    "period_start",
    "period_end",
    "timestamp_semantics",
    "quality_flags",
    "status",
  ];
  return (
    "\uFEFF" +
    [
      columns.map(safeCsvCell).join(","),
      ...rows.map((r) =>
        [
          r.observed_at,
          r.value,
          r.unit,
          r.provenance.kind,
          r.provenance.source_name,
          r.provenance.retrieved_at,
          r.period_start,
          r.period_end,
          r.timestamp_semantics,
          r.quality_flags.join("|"),
          r.status,
        ]
          .map(safeCsvCell)
          .join(","),
      ),
    ].join("\r\n")
  );
}
export function comparison(
  models: Model[],
  metrics: Metric[],
  dataset: string,
) {
  return models
    .filter((m) => m.dataset_version_id === dataset)
    .map((model) => ({
      model,
      metrics: Object.fromEntries(
        metrics
          .filter(
            (x) =>
              x.model_version === model.version &&
              x.dataset_version_id === dataset,
          )
          .map((x) => [x.metric, x]),
      ),
    }));
}
