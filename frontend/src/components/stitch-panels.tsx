"use client";

import { useState } from "react";
import {
  ArrowRight,
  Database,
  GitBranch,
  Layers3,
  MapPin,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { useApp } from "./providers";
import { Badge, Panel, SectionLink, State } from "./ui";
import { TrendChart } from "./charts";
import { api } from "@/lib/api";
import { latest, number, pollutants, time } from "@/lib/data";
import { useResource } from "@/lib/use-resource";

export function DashboardOutlook() {
  const { location } = useApp();
  const forecast = useResource(
    location ? `stitch-outlook:${location.id}` : null,
    () => api.external(location!.id, "pm25"),
  );
  return (
    <Panel
      className="dashboard-outlook"
      title="72-Hour PM2.5 Outlook"
      eyebrow="EXTERNAL ATMOSPHERIC FORECAST"
      action={<SectionLink href="/forecast">Full forecast</SectionLink>}
    >
      {forecast.loading || forecast.error ? (
        <State
          loading={forecast.loading}
          error={forecast.error}
          retry={forecast.reload}
        />
      ) : (
        <TrendChart
          timezone={location?.timezone}
          points={
            forecast.result?.data?.points.map((p) => ({
              at: p.valid_at,
              value: p.value,
            })) ?? []
          }
        />
      )}
    </Panel>
  );
}

export function CityComparison() {
  const { location, locations, kind } = useApp();
  const [choice, setChoice] = useState("");
  const other =
    locations.find((l) => l.id === choice && l.id !== location?.id) ??
    locations.find((l) => l.id !== location?.id);
  const left = useResource(
    location ? `city-compare:${location.id}:${kind}` : null,
    () => api.current(location!.id, kind),
  );
  const right = useResource(
    other ? `city-compare:${other.id}:${kind}` : null,
    () => api.current(other!.id, kind),
  );
  return (
    <Panel
      className="mt"
      title="City & Location Comparison"
      eyebrow="LIKE-FOR-LIKE CONCENTRATIONS"
      action={<MapPin size={18} className="green" />}
    >
      <div className="panel-body comparison-toolbar">
        <p className="small muted">
          Compare {location?.name ?? "your selection"} with another city. Each
          source timestamp stays attached; values may have different valid
          times.
        </p>
        <div>
          <label htmlFor="compare-city">Comparison city</label>
          <select
            id="compare-city"
            value={other?.id ?? ""}
            onChange={(e) => setChoice(e.target.value)}
          >
            {locations
              .filter((l) => l.id !== location?.id)
              .map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name}, {l.country_code}
                </option>
              ))}
          </select>
        </div>
      </div>
      {left.loading || right.loading || left.error || right.error ? (
        <State
          loading={left.loading || right.loading}
          error={left.error ?? right.error}
          retry={() => {
            left.reload();
            right.reload();
          }}
        />
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>POLLUTANT</th>
                <th>{location?.name}</th>
                <th>{other?.name}</th>
                <th>UNIT</th>
              </tr>
            </thead>
            <tbody>
              {pollutants.map((p) => {
                const a = latest(left.result?.data.measurements ?? [], p.code);
                const b = latest(right.result?.data.measurements ?? [], p.code);
                return (
                  <tr key={p.code}>
                    <td>{p.label}</td>
                    <td>
                      {number(a?.value)}
                      <small className="comparison-time">
                        {time(a?.observed_at, location?.timezone)}
                      </small>
                    </td>
                    <td>
                      {number(b?.value)}
                      <small className="comparison-time">
                        {time(b?.observed_at, other?.timezone)}
                      </small>
                    </td>
                    <td>{p.code === "co" ? "mg/m³" : "µg/m³"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <div className="panel-body small muted">
        {kind === "modelled_estimate"
          ? "Modelled grid estimates"
          : "Verified station observations only"}{" "}
        · no city ranking, health category or causal inference is assigned.
      </div>
    </Panel>
  );
}

export function LandingTelemetry() {
  const { location, locations } = useApp();
  const second =
    locations.find((l) => l.name === "Mumbai") ??
    locations.find((l) => l.id !== location?.id);
  const first = useResource(
    location ? `landing-telemetry:${location.id}` : null,
    () => api.current(location!.id, "modelled_estimate"),
  );
  const other = useResource(
    second ? `landing-telemetry:${second.id}` : null,
    () => api.current(second!.id, "modelled_estimate"),
  );
  return (
    <div className="landing-telemetry panel">
      <div className="telemetry-art" aria-hidden="true">
        <div className="telemetry-skyline" />
        <span>ATMOSPHERIC INTELLIGENCE · INDIA & BEYOND</span>
      </div>
      <div className="panel-body">
        <div className="telemetry-heading">
          <h2>Live City Telemetry Preview</h2>
          <Badge tone="cyan">Modelled grid</Badge>
        </div>
        <p className="small muted">
          Genuine provider responses · original valid times
        </p>
        {[
          { city: location, resource: first },
          { city: second, resource: other },
        ].map(({ city, resource }, i) => (
          <div className="telemetry-city" key={city?.id ?? i}>
            {resource.loading || resource.error ? (
              <State
                loading={resource.loading}
                error={resource.error}
                retry={resource.reload}
              />
            ) : (
              <>
                <div>
                  <strong>
                    {city?.name}, {city?.country_code}
                  </strong>
                  <p>
                    PM2.5:{" "}
                    {number(
                      latest(resource.result?.data.measurements ?? [], "pm25")
                        ?.value,
                    )}{" "}
                    µg/m³
                  </p>
                  <small>
                    {time(
                      latest(resource.result?.data.measurements ?? [], "pm25")
                        ?.observed_at,
                      city?.timezone,
                    )}
                  </small>
                </div>
                <Badge>Open-Meteo / CAMS</Badge>
              </>
            )}
          </div>
        ))}
        <SectionLink href="/dashboard">Open full city dashboard</SectionLink>
      </div>
    </div>
  );
}

export function LandingScience() {
  return (
    <>
      <section className="landing-section stitch-science">
        <div className="section-heading">
          <div>
            <span className="eyebrow green">FROM EVIDENCE TO INSIGHT</span>
            <h2>How AI Prediction Works</h2>
          </div>
          <p>
            A reproducible research pipeline that keeps time, provenance and
            validation in view.
          </p>
        </div>
        <div className="science-steps">
          {[
            {
              icon: Database,
              title: "Validated Telemetry",
              text: "Retrieve environmental history, preserve units and timestamps, and distinguish observed data from modelled grids.",
            },
            {
              icon: Layers3,
              title: "Leak-Free Engineering",
              text: "Build lagged features, past-only rolling windows and weather context without using future target values.",
            },
            {
              icon: GitBranch,
              title: "Chronological Split",
              text: "Separate training, validation and test periods, then compare regressors using recorded held-out metrics.",
            },
            {
              icon: Sparkles,
              title: "Forecast & SHAP",
              text: "Inspect saved research predictions and feature explanations, with limitations and source identity attached.",
            },
          ].map(({ icon: Icon, title, text }, i) => (
            <article className="panel info-card" key={title}>
              <div className="science-step-top">
                <span className="feature-icon">
                  <Icon size={21} />
                </span>
                <span className="step-index">0{i + 1}</span>
              </div>
              <h3>{title}</h3>
              <p>{text}</p>
            </article>
          ))}
        </div>
      </section>
      <section className="landing-section">
        <div className="section-heading">
          <div>
            <span className="eyebrow green">EVERY LAYER, ACCOUNTED FOR</span>
            <h2>Data Source Transparency</h2>
          </div>
          <p>
            Sources retain their own capabilities. Availability is never
            substituted with invented readings.
          </p>
        </div>
        <div className="source-grid">
          {[
            {
              name: "Open-Meteo",
              kind: "Modelled estimates & external forecasts",
              url: "https://open-meteo.com/",
              text: "Atmospheric concentrations, weather and supported recent history, with original retrieval and valid times.",
            },
            {
              name: "OpenStreetMap",
              kind: "Geographical context",
              url: "https://www.openstreetmap.org/copyright",
              text: "Interactive city and station geography. Geographic markers do not imply verified air-quality measurements.",
            },
            {
              name: "OpenAQ & CPCB",
              kind: "Access-dependent observed data",
              url: "https://openaq.org/",
              text: "Provider integrations require accessible, authorised observations. No station feed or official AQI is claimed without eligible evidence.",
            },
          ].map((s) => (
            <article className="panel info-card" key={s.name}>
              <Badge tone="cyan">{s.kind}</Badge>
              <h3 className="mt">{s.name}</h3>
              <p>{s.text}</p>
              <a
                className="text-link"
                href={s.url}
                target="_blank"
                rel="noreferrer"
              >
                Visit source <ArrowRight size={14} />
              </a>
            </article>
          ))}
        </div>
      </section>
      <section className="landing-section stack-section">
        <div className="section-heading">
          <div>
            <span className="eyebrow green">BUILT FOR MAINTAINABILITY</span>
            <h2>Production Technology Stack</h2>
          </div>
          <p>
            A typed interface, modular Python backend and reproducible
            data-science workflow.
          </p>
        </div>
        <div className="technology-grid">
          {[
            "Next.js + React",
            "TypeScript",
            "Tailwind CSS",
            "FastAPI + Python",
            "PostgreSQL",
            "Scikit-learn",
            "XGBoost + SHAP",
            "Leaflet + OpenStreetMap",
          ].map((name, i) => (
            <div className="technology-item" key={name}>
              <span className="step-index">0{i + 1}</span>
              <strong>{name}</strong>
              <ShieldCheck size={16} className="green" />
            </div>
          ))}
        </div>
      </section>
    </>
  );
}

export function EvidenceBars({
  items,
  unit,
}: {
  items: { label: string; value: number | null }[];
  unit: string;
}) {
  const maximum = Math.max(...items.map((i) => i.value ?? 0), 1);
  return (
    <div className="evidence-bars">
      {items.map((item, i) => (
        <div key={`${item.label}:${i}`}>
          <div className="evidence-bar-label">
            <span>{item.label}</span>
            <strong>
              {number(item.value, 3)} <small>{unit}</small>
            </strong>
          </div>
          <div className="evidence-bar-track">
            <span
              style={{
                width: `${item.value === null ? 0 : (Math.max(0, item.value) / maximum) * 100}%`,
              }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

export function SampleQuality({
  valid,
  returned,
}: {
  valid: number;
  returned: number;
}) {
  const percent = returned ? (valid / returned) * 100 : 0;
  return (
    <Panel
      title="Returned Sample Quality"
      eyebrow="NO MISSING-INTERVAL IMPUTATION"
    >
      <div className="quality-layout">
        <div
          className="quality-ring"
          style={{
            background: `conic-gradient(var(--green) ${percent}%, var(--panel-hover) 0)`,
          }}
        >
          <div>
            <strong>{number(percent, 1)}%</strong>
            <span>usable returned</span>
          </div>
        </div>
        <div>
          <div className="summary-row">
            <span>Valid numerical values</span>
            <strong>{valid}</strong>
          </div>
          <div className="summary-row">
            <span>Withheld / missing values</span>
            <strong>{returned - valid}</strong>
          </div>
          <p className="small muted mt">
            Based on returned rows in the selected series, not proof of complete
            hourly coverage or official averaging-window eligibility.
          </p>
        </div>
      </div>
    </Panel>
  );
}
