"use client";
import { EvidenceBars, SampleQuality } from "@/components/stitch-panels";
import { useMemo, useState } from "react";
import { Download, Filter } from "lucide-react";
import { api } from "@/lib/api";
import {
  aggregate,
  historyCsv,
  kindLabel,
  measurementPoints,
  number,
  pollutants,
  seriesKey,
} from "@/lib/data";
import { useResource } from "@/lib/use-resource";
import type { Pollutant, Measurement } from "@/lib/types";
import { useApp } from "@/components/providers";
import {
  Badge,
  MetaLine,
  Notice,
  PageTitle,
  Panel,
  Scope,
  State,
} from "@/components/ui";
import { TrendChart } from "@/components/charts";
const EMPTY_ROWS: Measurement[] = [];
export function History() {
  const { location, kind } = useApp();
  const [pollutant, setPollutant] = useState<Pollutant>("pm25");
  const [interval, setInterval] = useState<"hour" | "day" | "week" | "month">(
    "day",
  );
  const [start, setStart] = useState(() =>
    new Date(Date.now() - 30 * 86400000).toISOString().slice(0, 10),
  );
  const [end, setEnd] = useState(() => new Date().toISOString().slice(0, 10));
  const [range, setRange] = useState({ start, end });
  const [validation, setValidation] = useState("");
  const rows = useResource(
    location
      ? `history:${location.id}:${kind}:${pollutant}:${range.start}:${range.end}`
      : null,
    () =>
      api.history(
        location!.id,
        kind,
        pollutant,
        `${range.start}T00:00:00Z`,
        `${range.end}T00:00:00Z`,
      ),
  );
  const raw = rows.result?.data ?? EMPTY_ROWS;
  const seriesKeys = useMemo(
    () => [...new Set(raw.map((r) => seriesKey(r)))],
    [raw],
  );
  const [series, setSeries] = useState("");
  const selected = seriesKeys.includes(series) ? series : seriesKeys[0];
  const filtered = useMemo(
    () => raw.filter((r) => seriesKey(r) === selected),
    [raw, selected],
  );
  const timezone = location?.timezone ?? "Asia/Kolkata";
  const points = useMemo(
    () =>
      aggregate(
        interval === "hour"
          ? measurementPoints(filtered)
          : filtered.map((r) => ({ at: r.observed_at, value: r.value })),
        interval,
        timezone,
      ),
    [filtered, interval, timezone],
  );
  const values = useMemo(
    () => filtered.flatMap((r) => (r.value === null ? [] : [r.value])),
    [filtered],
  );
  const unit = filtered[0]?.unit ?? (pollutant === "co" ? "mg/m³" : "µg/m³");
  const apply = (e: React.FormEvent) => {
    e.preventDefault();
    const days = (Date.parse(end) - Date.parse(start)) / 86400000;
    if (!Number.isFinite(days) || days <= 0 || days > 366) {
      setValidation("Choose a positive UTC date range of at most 366 days.");
      return;
    }
    setValidation("");
    setRange({ start, end });
  };
  const download = () => {
    const blob = new Blob([historyCsv(filtered)], {
      type: "text/csv;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `aerosense-${pollutant}-${range.start}-${range.end}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <>
      <PageTitle
        title="Historical Air Quality Analytics"
        eyebrow="HISTORICAL ANALYTICS"
        description="Explore retained environmental samples. Understand the pattern without losing the provenance."
        action={
          <button
            className="button secondary"
            disabled={!filtered.length || rows.loading}
            onClick={download}
            title={
              !filtered.length
                ? "Load history before exporting"
                : "Export the selected series and full provenance"
            }
          >
            <Download size={14} />
            Export CSV
          </button>
        }
      />
      <Scope />
      <form className="filters" onSubmit={apply}>
        <div>
          <label htmlFor="history-pollutant">Pollutant</label>
          <select
            id="history-pollutant"
            value={pollutant}
            onChange={(e) => setPollutant(e.target.value as Pollutant)}
          >
            {pollutants.map((p) => (
              <option key={p.code} value={p.code}>
                {p.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="history-start">Start date · UTC</label>
          <input
            id="history-start"
            type="date"
            value={start}
            onChange={(e) => setStart(e.target.value)}
            required
          />
        </div>
        <div>
          <label htmlFor="history-end">End date · UTC, exclusive</label>
          <input
            id="history-end"
            type="date"
            value={end}
            onChange={(e) => setEnd(e.target.value)}
            required
          />
        </div>
        <button className="button secondary" type="submit">
          <Filter size={13} />
          Apply range
        </button>
      </form>
      {validation && (
        <p role="alert" className="form-error mb">
          {validation}
        </p>
      )}
      {rows.loading || rows.error ? (
        <Panel>
          <State
            loading={rows.loading}
            error={rows.error}
            retry={rows.reload}
          />
        </Panel>
      ) : (
        <>
          <div className="weather-row mb">
            {[
              {
                label: "Available valid samples",
                value: number(values.length, 0),
                unit: "",
              },
              {
                label: "Sample mean",
                value: number(
                  values.length
                    ? values.reduce((a, b) => a + b, 0) / values.length
                    : null,
                  2,
                ),
                unit,
              },
              {
                label: "Highest retained sample",
                value: number(values.length ? Math.max(...values) : null, 2),
                unit,
              },
            ].map((x) => (
              <div className="panel weather-card" key={x.label}>
                <div>
                  <p>{x.label}</p>
                  <strong>
                    {x.value}
                    <span className="stat-unit">{x.unit}</span>
                  </strong>
                </div>
              </div>
            ))}
          </div>
          <Panel
            title={`${pollutants.find((p) => p.code === pollutant)?.label} · ${interval === "hour" ? "retained samples" : `${interval === "day" ? "daily" : interval === "week" ? "weekly" : "monthly"} sample means`}`}
            action={
              <div className="tabs">
                {(["hour", "day", "week", "month"] as const).map((i) => (
                  <button
                    key={i}
                    aria-pressed={interval === i}
                    onClick={() => setInterval(i)}
                  >
                    {i === "hour"
                      ? "Hourly"
                      : i === "day"
                        ? "Daily"
                        : i === "week"
                          ? "Weekly"
                          : "Monthly"}
                  </button>
                ))}
              </div>
            }
          >
            {seriesKeys.length > 1 && (
              <div className="panel-body">
                <label htmlFor="history-series">Source / station series</label>
                <select
                  id="history-series"
                  value={selected}
                  onChange={(e) => setSeries(e.target.value)}
                >
                  {seriesKeys.map((k) => (
                    <option key={k} value={k}>
                      {k}
                    </option>
                  ))}
                </select>
              </div>
            )}
            <TrendChart
              points={points}
              timezone={location?.timezone}
              aggregated={interval !== "hour"}
              unit={unit}
            />
            <div className="panel-body">
              <Notice>
                {kindLabel(kind)} · {selected ?? "No source series"} · Means use
                available samples only. Missing intervals are not imputed;
                daily, weekly and monthly summaries do not certify complete
                coverage or AQI.
              </Notice>
            </div>
          </Panel>
          <div className="grid-equal mt">
            <SampleQuality valid={values.length} returned={filtered.length} />
            <Panel
              title="Period Concentration Comparison"
              eyebrow="AVAILABLE SAMPLE MEANS"
            >
              <EvidenceBars
                unit={unit}
                items={points
                  .slice(-8)
                  .map((p) => ({ label: p.at, value: p.value }))}
              />
              <div className="panel-body small muted">
                Most recent eight displayed periods ·{" "}
                {pollutants.find((p) => p.code === pollutant)?.label}.
                Pollutants with different units or overlapping particle
                fractions are not combined into a fictional share.
              </div>
            </Panel>
          </div>
          <MetaLine meta={rows.result?.meta} />
          <Panel
            title="Period analysis"
            action={<Badge>{kindLabel(kind)}</Badge>}
          >
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>PERIOD · {location?.timezone ?? "Asia/Kolkata"}</th>
                    <th>{interval === "hour" ? "VALUE" : "SAMPLE MEAN"}</th>
                    <th>SAMPLE COUNT</th>
                  </tr>
                </thead>
                <tbody>
                  {points.map((p, i) => (
                    <tr key={`${p.at}-${i}`}>
                      <td>{p.at}</td>
                      <td>
                        {number(p.value, 2)} {unit}
                      </td>
                      <td>{p.count ?? (p.value === null ? 0 : 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!points.length && (
                <State
                  title="No retained samples in this range"
                  description="Try a different date range, source kind or location. No historical data is invented."
                />
              )}
            </div>
          </Panel>
        </>
      )}
    </>
  );
}
