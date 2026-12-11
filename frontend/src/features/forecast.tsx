"use client";
import { useState } from "react";
import { CalendarDays, Clock3, Info, Waves } from "lucide-react";
import { useApp } from "@/components/providers";
import {
  Badge,
  MetaLine,
  Notice,
  PageTitle,
  Panel,
  ResearchNotice,
  Scope,
  SectionLink,
  State,
} from "@/components/ui";
import { TrendChart } from "@/components/charts";
import { api } from "@/lib/api";
import { aggregate, number, pollutants, time } from "@/lib/data";
import type { Pollutant } from "@/lib/types";
import { useResource } from "@/lib/use-resource";
import { useDataRefresh } from "@/lib/use-data-refresh";

export function Forecast() {
  const { location, publicMode } = useApp();
  const [tab, setTab] = useState<"external" | "research">("external");
  const [pollutant, setPollutant] = useState<Pollutant>("pm25");
  const [interval, setInterval] = useState<"hour" | "day">("hour");
  const [lead, setLead] = useState(24);
  const external = useResource(
    location && tab === "external"
      ? `external:${location.id}:${pollutant}`
      : null,
    () => api.external(location!.id, pollutant),
  );
  const prediction = useResource(
    location && tab === "research"
      ? `research:${location.id}:${pollutant}:${lead}`
      : null,
    () => api.prediction(location!.id, pollutant, lead),
  );
  const raw = external.result?.data;
  const point = prediction.result?.data;
  const refresh = useDataRefresh(location?.id, () => {
    external.reload();
    prediction.reload();
  });
  const samples =
    raw?.points.map((p) => ({ at: p.valid_at, value: p.value })) ?? [];
  const daily = aggregate(
    samples,
    interval,
    location?.timezone ?? "Asia/Kolkata",
  );
  const backtest = useResource(
    point ? `forecast-backtest:${point.model_version}` : null,
    () => api.backtest(point!.model_version),
  );
  const historic = backtest.result?.data;
  return (
    <>
      <PageTitle
        title="Air Quality Forecasting"
        eyebrow="AIR QUALITY FORECASTING"
        description="Atmospheric forecasts and research predictions, with their origins kept clear."
      />
      <Scope source={false} />
      <div className="mb">
        <button
          className="button secondary"
          disabled={!location || refresh.busy}
          onClick={() => void refresh.run()}
        >
          {refresh.busy
            ? "Retrieving real provider data…"
            : "Retrieve latest estimates & external forecast"}
        </button>
        {(refresh.message || refresh.error) && (
          <p
            className={refresh.error ? "form-error mt" : "small muted mt"}
            role="status"
          >
            {refresh.error || refresh.message}
          </p>
        )}
      </div>
      <div className="filters">
        <div className="tabs">
          <button
            aria-pressed={tab === "external"}
            onClick={() => setTab("external")}
          >
            <Waves size={12} className="inline mr-1" />
            External forecast
          </button>
          {publicMode ? (
            <SectionLink href="/models">
              Published ML research reports
            </SectionLink>
          ) : (
            <button
              aria-pressed={tab === "research"}
              onClick={() => setTab("research")}
            >
              Research ML · opt in
            </button>
          )}
        </div>
        <div>
          <label htmlFor="forecast-pollutant">Pollutant</label>
          <select
            id="forecast-pollutant"
            value={pollutant}
            onChange={(e) => setPollutant(e.target.value as Pollutant)}
          >
            {pollutants.map((p) => (
              <option value={p.code} key={p.code}>
                {p.label}
              </option>
            ))}
          </select>
        </div>
        {tab === "research" && (
          <div>
            <label htmlFor="forecast-lead">Trained lead</label>
            <select
              id="forecast-lead"
              value={lead}
              onChange={(e) => setLead(Number(e.target.value))}
            >
              {[1, 6, 12, 24, 48, 72].map((h) => (
                <option key={h} value={h}>
                  +{h} hours
                </option>
              ))}
            </select>
          </div>
        )}
      </div>
      {tab === "research" && (
        <div className="mb">
          <ResearchNotice />
        </div>
      )}
      {tab === "external" && raw && (
        <div className="forecast-kpis">
          {[
            {
              label: "Forecast samples",
              value: raw.points.filter((p) => p.value !== null).length,
              unit: "hours",
            },
            {
              label: "Lowest available",
              value: samples.some((p) => p.value !== null)
                ? Math.min(
                    ...samples.flatMap((p) =>
                      p.value === null ? [] : [p.value],
                    ),
                  )
                : null,
              unit: raw.points[0]?.unit,
            },
            {
              label: "Highest available",
              value: samples.some((p) => p.value !== null)
                ? Math.max(
                    ...samples.flatMap((p) =>
                      p.value === null ? [] : [p.value],
                    ),
                  )
                : null,
              unit: raw.points[0]?.unit,
            },
          ].map((k) => (
            <article className="panel forecast-kpi" key={k.label}>
              <span>{k.label}</span>
              <strong>
                {number(k.value)} <small>{k.unit}</small>
              </strong>
              <Badge tone="cyan">External forecast</Badge>
            </article>
          ))}
        </div>
      )}
      <div className="grid-2">
        <Panel
          title={
            tab === "external"
              ? "Atmospheric pollutant outlook"
              : "Research prediction"
          }
          eyebrow={
            tab === "external"
              ? "THIRD-PARTY FORECAST · UP TO 72 HOURS"
              : "EXPERIMENTAL · EVALUATED LEADS ONLY"
          }
          action={
            tab === "external" ? (
              <div className="tabs">
                <button
                  aria-pressed={interval === "hour"}
                  onClick={() => setInterval("hour")}
                >
                  <Clock3 size={11} className="inline mr-1" />
                  Hourly
                </button>
                <button
                  aria-pressed={interval === "day"}
                  onClick={() => setInterval("day")}
                >
                  <CalendarDays size={11} className="inline mr-1" />
                  Daily
                </button>
              </div>
            ) : (
              <Badge tone="amber">Research only</Badge>
            )
          }
        >
          {tab === "external" ? (
            external.loading || external.error ? (
              <State
                loading={external.loading}
                error={external.error}
                retry={external.reload}
              />
            ) : raw ? (
              <>
                <TrendChart
                  points={daily}
                  unit={raw.points[0]?.unit}
                  timezone={location?.timezone}
                  aggregated={interval === "day"}
                />
                <div className="panel-body small muted">
                  {interval === "day"
                    ? "Means of available forecast samples, grouped by local date. Partial days are not complete 24-hour averages or AQI."
                    : "Provider forecast samples; no measured observations are implied."}
                  <div className="mt">
                    <a
                      className="text-link"
                      href={raw.source_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      {raw.source_name}
                    </a>{" "}
                    · {raw.attribution}
                  </div>
                </div>
              </>
            ) : (
              <State
                title="No stored external forecast"
                description="This location has no retained atmospheric forecast. An operator must ingest a supported provider run."
              />
            )
          ) : prediction.loading || prediction.error ? (
            <State
              loading={prediction.loading}
              error={prediction.error}
              retry={prediction.reload}
            />
          ) : point ? (
            <div className="panel-body">
              <div className="stat-value green mt">
                {number(point.value, 2)}
                <span className="stat-unit">{point.unit}</span>
              </div>
              <p className="small muted mt">
                {pollutants.find((x) => x.code === pollutant)?.label} at{" "}
                {time(point.valid_at, location?.timezone)} · +
                {point.horizon_hours}h from hourly grid origin
              </p>
              <div className="mt">
                <Notice tone="amber">
                  A single trained lead is a point prediction. No continuous
                  hourly curve or uncertainty band is inferred.
                </Notice>
              </div>
              {point.limitations.map((l) => (
                <p className="small muted mt" key={l}>
                  {l}
                </p>
              ))}
              <div className="mt">
                <Badge tone="cyan">
                  Target: {point.training_target_kind.replaceAll("_", " ")}
                </Badge>
              </div>
            </div>
          ) : (
            <State
              title="Prediction unavailable"
              description={
                prediction.result?.meta.warnings
                  .join(" · ")
                  .replaceAll("_", " ")
                  .toLowerCase() ||
                "No eligible trained model or sufficiently fresh inputs for this location, pollutant and lead."
              }
            />
          )}
        </Panel>
        <Panel
          title="Forecast context"
          action={<Info size={16} className="muted" />}
        >
          <div className="panel-body">
            <div className="summary-row">
              <span>Selected location</span>
              <strong>{location?.name ?? "None"}</strong>
            </div>
            <div className="summary-row">
              <span>Origin</span>
              <strong>
                {tab === "external"
                  ? "Third-party atmosphere"
                  : "Research ML prediction"}
              </strong>
            </div>
            <div className="summary-row">
              <span>Issued</span>
              <strong>
                {time(
                  tab === "external" ? raw?.issued_at : point?.issued_at,
                  location?.timezone,
                )}
              </strong>
            </div>
            <div className="summary-row">
              <span>{tab === "external" ? "Retrieved" : "Grid origin"}</span>
              <strong>
                {time(
                  tab === "external" ? raw?.retrieved_at : point?.origin_at,
                  location?.timezone,
                )}
              </strong>
            </div>
            {point && tab === "research" && (
              <div className="summary-row">
                <span>Algorithm</span>
                <strong>{point.algorithm.replaceAll("_", " ")}</strong>
              </div>
            )}
            <div className="summary-row">
              <span>Predicted AQI</span>
              <Badge tone="amber">Unavailable</Badge>
            </div>
            <p className="small muted mt">
              No AQI category is assigned without eligible concentration windows
              and verified CPCB methodology. Forecast concentrations are not an
              official AQI.
            </p>
          </div>
        </Panel>
      </div>
      <MetaLine
        meta={
          tab === "external" ? external.result?.meta : prediction.result?.meta
        }
      />
      {tab === "external" && raw && (
        <Panel
          title={
            interval === "day"
              ? "Daily sample summary"
              : "Hourly forecast samples"
          }
          action={<Badge tone="cyan">External forecast</Badge>}
        >
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>VALID TIME · {location?.timezone}</th>
                  <th>{pollutants.find((p) => p.code === pollutant)?.label}</th>
                  <th>
                    {interval === "day" ? "AVAILABLE SAMPLES" : "QUALITY"}
                  </th>
                </tr>
              </thead>
              <tbody>
                {daily.map((p, i) => (
                  <tr key={`${p.at}-${i}`}>
                    <td>
                      {interval === "day"
                        ? p.at
                        : time(p.at, location?.timezone)}
                    </td>
                    <td>
                      {number(p.value, 2)} {raw.points[0]?.unit}
                    </td>
                    <td>
                      {interval === "day"
                        ? `${p.count} samples`
                        : raw.points[i]?.quality_flags.join(", ") ||
                          "No provider flags"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
      {tab === "research" && point && (
        <Panel
          title="Actual versus predicted · held-out evaluation"
          eyebrow="HISTORICAL BACKTEST · NOT LIVE VALIDATION"
          action={<Badge tone="amber">Modelled targets</Badge>}
        >
          {backtest.loading || backtest.error ? (
            <State
              loading={backtest.loading}
              error={backtest.error}
              retry={backtest.reload}
            />
          ) : (
            <>
              <TrendChart
                comparison
                points={
                  historic?.points.map((p) => ({
                    at: String(p.target_at),
                    value: null,
                    actual: typeof p.actual === "number" ? p.actual : null,
                    predicted:
                      typeof p[point.algorithm] === "number"
                        ? (p[point.algorithm] as number)
                        : null,
                  })) ?? []
                }
                timezone={location?.timezone}
                unit={point.unit}
              />
              <div className="panel-body small muted">
                First {historic?.points.length ?? 0} held-out pairs. These are
                historical modelled targets, not later observed outcomes of
                today’s prediction.
              </div>
            </>
          )}
        </Panel>
      )}
    </>
  );
}
