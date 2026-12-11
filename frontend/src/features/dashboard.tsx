"use client";
import { DashboardOutlook } from "@/components/stitch-panels";
import { useEffect, useRef, useState } from "react";
import { useDataRefresh } from "@/lib/use-data-refresh";
import {
  Clock3,
  CloudSun,
  Droplets,
  ExternalLink,
  RefreshCw,
  Thermometer,
  Wind,
} from "lucide-react";
import { useApp } from "@/components/providers";
import {
  Badge,
  MetaLine,
  Notice,
  PageTitle,
  Panel,
  Scope,
  SectionLink,
  State,
} from "@/components/ui";
import { TrendChart } from "@/components/charts";
import { api } from "@/lib/api";
import {
  kindLabel,
  latest,
  measurementPoints,
  number,
  pollutants,
  seriesKey,
  time,
} from "@/lib/data";
import { useResource } from "@/lib/use-resource";
import type { Measurement } from "@/lib/types";

export function AQICard() {
  const { location, kind } = useApp();
  const current = useResource(
    location ? `aqi-context:${location.id}:${kind}` : null,
    () => api.current(location!.id, kind),
  );
  const pm = latest(current.result?.data.measurements ?? [], "pm25");
  return (
    <Panel
      className="aqi-card"
      title="Air quality at a glance"
      action={<Badge tone="cyan">PM2.5 · concentration</Badge>}
    >
      {current.loading || current.error ? (
        <State
          loading={current.loading}
          error={current.error}
          retry={current.reload}
        />
      ) : (
        <div className="panel-body">
          <p className="eyebrow">
            {location?.name} · {kindLabel(kind)}
          </p>
          <div className="brief-number">
            {number(pm?.value)} <span>µg/m³</span>
          </div>
          <p className="small muted">
            Valid {time(pm?.observed_at, location?.timezone)}
          </p>
          <div className="aqi-caption">
            <strong>Concentration, with context</strong>CPCB AQI requires
            eligible averaging windows and pollutant coverage. This value is
            PM2.5, not an AQI score.
          </div>
          <SectionLink href="/health">
            Read your environmental briefing
          </SectionLink>
        </div>
      )}
    </Panel>
  );
}
function Reading({
  row,
  label,
  name,
}: {
  row: Measurement | undefined;
  label: string;
  name: string;
}) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <strong>{label}</strong>
        <Wind size={15} />
      </div>
      <div className="stat-value">
        {number(row?.value)}
        <span className="stat-unit">
          {row?.unit ?? (label === "CO" ? "mg/m³" : "µg/m³")}
        </span>
      </div>
      <div className="stat-description">{name}</div>
      <div className={`stat-status ${row?.status === "stale" ? "stale" : ""}`}>
        <Clock3 size={10} />
        {row
          ? `${row.status} · ${time(row.observed_at)}`
          : "No stored measurement"}
      </div>
    </div>
  );
}
export function Dashboard() {
  const { location, kind, locationError, publicMode } = useApp();
  const [windowDays, setWindowDays] = useState(7);
  const current = useResource(
    location ? `current:${location.id}:${kind}` : null,
    () => api.current(location!.id, kind),
  );
  const end = new Date();
  const start = new Date(end.getTime() - windowDays * 86400000);
  const history = useResource(
    location ? `dashboard-history:${location.id}:${kind}:${windowDays}` : null,
    () =>
      api.history(
        location!.id,
        kind,
        "pm25",
        start.toISOString(),
        end.toISOString(),
      ),
  );
  const sources = useResource("sources", api.sources);
  const refresh = useDataRefresh(location?.id, () => {
    current.reload();
    history.reload();
    sources.reload();
  });
  const autoRefreshed = useRef(new Set<string>());
  const runRefresh = refresh.run;
  useEffect(() => {
    if (
      location &&
      kind === "modelled_estimate" &&
      ["unavailable", "stale"].includes(current.result?.meta.status ?? "") &&
      !autoRefreshed.current.has(location.id)
    ) {
      autoRefreshed.current.add(location.id);
      void runRefresh();
    }
  }, [location, kind, current.result?.meta.status, runRefresh]);
  const data = current.result?.data;
  const all = data ? [...data.measurements, ...data.weather] : [];
  const newest = all
    .map((x) => x.observed_at)
    .sort()
    .at(-1);
  const rawRows = history.result?.data ?? [];
  const firstSeries = rawRows[0] ? seriesKey(rawRows[0]) : null;
  const rows = rawRows.filter((r) => seriesKey(r) === firstSeries);
  return (
    <>
      <PageTitle
        title="Real-Time Air Quality Dashboard"
        description="A clearer view of your environment, with the context behind every reading."
        action={
          <button
            className="button secondary"
            disabled={refresh.busy}
            onClick={() => void refresh.run()}
          >
            <RefreshCw size={14} />
            {refresh.busy ? "Retrieving…" : "Refresh estimates"}
          </button>
        }
      />
      <Scope />
      {(refresh.message || refresh.error) && (
        <div className="mb">
          <Notice tone={refresh.error ? "amber" : "cyan"}>
            {refresh.error || refresh.message}
            {kind === "station_observation"
              ? " Station observations are never replaced with estimates."
              : ""}
          </Notice>
        </div>
      )}
      {locationError && <Notice tone="amber">{locationError}</Notice>}
      {!location && !locationError && (
        <Notice>
          Select a saved location or find one in the location explorer.
        </Notice>
      )}
      {current.loading || current.error ? (
        <Panel>
          <State
            loading={current.loading}
            error={current.error}
            retry={current.reload}
          />
        </Panel>
      ) : (
        <>
          <div className="stitch-dashboard-top">
            <div className="dashboard-overview">
              <AQICard />
              <div className="meta-line">
                <span className="status-dot" />
                <span>{kindLabel(kind)}</span>
                <span>{location?.name ?? "No location selected"}</span>
              </div>
            </div>
            <div className="dashboard-meteorology">
              <div className="weather-row">
                {[
                  {
                    code: "temperature",
                    label: "Temperature",
                    unit: "°C",
                    icon: Thermometer,
                  },
                  {
                    code: "humidity",
                    label: "Relative humidity",
                    unit: "%",
                    icon: Droplets,
                  },
                  {
                    code: "wind_speed",
                    label: "Wind speed",
                    unit: "m/s",
                    icon: Wind,
                  },
                ].map(({ code, label, unit, icon: Icon }) => {
                  const row = latest(data?.weather ?? [], code);
                  return (
                    <div className="panel weather-card" key={code}>
                      <Icon size={25} />
                      <div>
                        <p>{label}</p>
                        <strong>
                          {number(row?.value)}
                          <span className="stat-unit">{row?.unit ?? unit}</span>
                        </strong>
                        <p>
                          {row
                            ? `${row.status} · ${time(row.observed_at, location?.timezone)}`
                            : "No weather data"}
                        </p>
                      </div>
                    </div>
                  );
                })}
              </div>
              <DashboardOutlook />
            </div>
          </div>
          <div className="section-kicker">
            <h2>Pollutant Concentrations</h2>
            <span>Source-attributed · original units · valid timestamps</span>
          </div>
          <div className="stats-grid">
            {pollutants.map((p) => (
              <Reading
                key={p.code}
                row={latest(data?.measurements ?? [], p.code)}
                label={p.label}
                name={p.name}
              />
            ))}
          </div>
          <MetaLine meta={current.result?.meta} />
        </>
      )}
      <div className="grid-2 mt">
        <Panel
          title="Pollution over time"
          eyebrow="PM2.5 · AVAILABLE HISTORY"
          action={
            <div className="tabs">
              {[1, 7, 30].map((d) => (
                <button
                  key={d}
                  aria-pressed={d === windowDays}
                  onClick={() => setWindowDays(d)}
                >
                  {d === 1 ? "24H" : `${d}D`}
                </button>
              ))}
            </div>
          }
        >
          {history.loading || history.error ? (
            <State
              loading={history.loading}
              error={history.error}
              retry={history.reload}
            />
          ) : (
            <TrendChart
              points={measurementPoints(rows)}
              timezone={location?.timezone}
            />
          )}
          <div className="panel-body small muted">
            {kindLabel(kind)} · {rows.length} retained samples from one
            source/spatial series.{" "}
            <SectionLink href="/analytics">
              Open historical analytics
            </SectionLink>
          </div>
        </Panel>
        <Panel
          title="Data provenance"
          action={
            <Badge tone="cyan">
              <CloudSun size={10} />
              SOURCE CONTEXT
            </Badge>
          }
        >
          <div className="panel-body">
            <div className="summary-row">
              <span>Location</span>
              <strong>{location?.name ?? "Not selected"}</strong>
            </div>
            <div className="summary-row">
              <span>Data type</span>
              <strong>{kindLabel(kind)}</strong>
            </div>
            <div className="summary-row">
              <span>Latest sample</span>
              <strong>{time(newest, location?.timezone)}</strong>
            </div>
            <div className="summary-row">
              <span>Timezone</span>
              <strong>{location?.timezone ?? "Asia/Kolkata"}</strong>
            </div>
            <div className="summary-row">
              <span>Spatial support</span>
              <strong>
                {kind === "modelled_estimate"
                  ? "Atmospheric grid"
                  : "Verified stations only"}
              </strong>
            </div>
            {[
              ...new Map(
                all.map((r) => [r.provenance.source_name, r.provenance]),
              ).values(),
            ].map((p) => (
              <div key={p.source_name} className="mt">
                <a
                  className="text-link"
                  href={p.source_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  {p.source_name}
                  <ExternalLink size={12} />
                </a>
                <p className="small muted mt">
                  {p.attribution} · Retrieved{" "}
                  {time(p.retrieved_at, location?.timezone)}
                </p>
              </div>
            ))}
          </div>
        </Panel>
      </div>
      <div className="grid-2 mt">
        <Panel
          title="Connected environmental sources"
          action={<SectionLink href="/insights">View transparency</SectionLink>}
        >
          {sources.loading || sources.error ? (
            <State
              loading={sources.loading}
              error={sources.error}
              retry={sources.reload}
            />
          ) : (
            <div className="source-list">
              {sources.result?.data.map((s) => (
                <div className="source-item" key={s.code}>
                  <span className="source-symbol">
                    {s.name.slice(0, 2).toUpperCase()}
                  </span>
                  <div>
                    <a href={s.source_url} target="_blank" rel="noreferrer">
                      <strong>{s.name}</strong>
                    </a>
                    <p>
                      {publicMode
                        ? "Direct provider queries · timestamps above"
                        : s.latest_ingestion_at
                          ? `Last ingestion ${time(s.latest_ingestion_at)}`
                          : "No verified ingestion yet"}
                    </p>
                  </div>
                  <Badge tone={s.configured ? "cyan" : "amber"}>
                    {publicMode ? "Direct API" : s.status.replaceAll("_", " ")}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </Panel>
        <article className="panel info-card">
          <span className="feature-icon">
            <CloudSun size={22} />
          </span>
          <h3>Look ahead, with perspective.</h3>
          <p>
            Compare external atmospheric forecasts with research ML predictions.
            Every view preserves its source, issue time and scientific
            limitations.
          </p>
          <SectionLink href="/forecast">Explore the forecast</SectionLink>
          <div className="mt">
            <Notice>
              Research predictions are optional. Operational models have not
              been promoted.
            </Notice>
          </div>
        </article>
      </div>
    </>
  );
}
