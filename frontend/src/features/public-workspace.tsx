"use client";

import { useEffect, useState } from "react";
import {
  Bell,
  Download,
  MapPin,
  RefreshCw,
  Settings2,
  ShieldCheck,
} from "lucide-react";
import { useApp } from "@/components/providers";
import {
  Badge,
  Notice,
  PageTitle,
  Panel,
  Scope,
  SectionLink,
  State,
} from "@/components/ui";
import { TrendChart } from "@/components/charts";
import { api } from "@/lib/api";
import { browserStorage } from "@/lib/browser-storage";
import { latest, number, pollutants, time } from "@/lib/data";
import type { Pollutant } from "@/lib/types";
import { useResource } from "@/lib/use-resource";

export function EnvironmentalBrief({ health = false }: { health?: boolean }) {
  const { location } = useApp();
  const data = useResource(location ? `brief:${location.id}` : null, () =>
    api.current(location!.id, "modelled_estimate"),
  );
  const forecast = useResource(
    location ? `brief-forecast:${location.id}` : null,
    () => api.external(location!.id, "pm25"),
  );
  const rows = data.result?.data.measurements ?? [];
  const weather = data.result?.data.weather ?? [];
  const pm = latest(rows, "pm25");
  const future = (forecast.result?.data?.points ?? []).filter(
    (p) => p.value !== null,
  );
  const peak = future.reduce<(typeof future)[number] | null>(
    (best, p) => (!best || p.value! > best.value! ? p : best),
    null,
  );
  return (
    <>
      <Panel
        title={
          health
            ? "Your environmental briefing"
            : "Evidence from your selected city"
        }
        action={<Badge tone="cyan">Modelled · not station observations</Badge>}
      >
        {data.loading || data.error ? (
          <State
            loading={data.loading}
            error={data.error}
            retry={data.reload}
          />
        ) : (
          <div className="panel-body">
            <div className="brief-hero">
              <div>
                <p className="eyebrow">{location?.name} · PM2.5</p>
                <div className="brief-number">
                  {number(pm?.value)} <span>µg/m³</span>
                </div>
                <p className="small muted">
                  Valid {time(pm?.observed_at, location?.timezone)} · retrieved{" "}
                  {time(pm?.provenance.retrieved_at, location?.timezone)}
                </p>
              </div>
              <ShieldCheck size={42} className="green" />
            </div>
            <div className="grid-equal mt">
              {weather.map((r) => (
                <div className="mini-evidence" key={r.variable}>
                  <span>{r.variable.replaceAll("_", " ")}</span>
                  <strong>
                    {number(r.value)} {r.unit}
                  </strong>
                </div>
              ))}
            </div>
            <p className="small muted mt">
              {pm?.provenance.attribution} · A grid estimate describes an area;
              roadside and indoor conditions can differ. No medical or CPCB AQI
              category is inferred.
            </p>
          </div>
        )}
      </Panel>
      <div className="grid-equal mt">
        <Panel
          title="Next 72 hours · PM2.5"
          action={<Badge>External atmospheric forecast</Badge>}
        >
          {forecast.loading || forecast.error ? (
            <State
              loading={forecast.loading}
              error={forecast.error}
              retry={forecast.reload}
            />
          ) : (
            <>
              <TrendChart
                timezone={location?.timezone}
                points={future.map((p) => ({ at: p.valid_at, value: p.value }))}
              />
              <div className="panel-body small muted">
                {peak
                  ? `Highest available forecast: ${number(peak.value)} µg/m³ at ${time(peak.valid_at, location?.timezone)}.`
                  : "The provider has not returned numeric forecast samples."}{" "}
                This is a forecast, not a measured exposure.
              </div>
            </>
          )}
        </Panel>
        <Panel
          title={health ? "Make informed plans" : "What the evidence tells you"}
        >
          <div className="panel-body form-stack">
            <article>
              <h3>Read concentrations in context</h3>
              <p className="small muted">
                PM2.5 and PM10 describe particle mass. Gases use their own
                units. A single hour cannot be compared directly with a 24-hour
                guideline or converted into a verified daily AQI.
              </p>
            </article>
            <article>
              <h3>Compare the outlook</h3>
              <p className="small muted">
                Use the forecast chart to compare modelled conditions across
                upcoming hours. Forecast variation does not identify pollution
                causes or guarantee safe exposure.
              </p>
            </article>
            <article>
              <h3>Check official guidance</h3>
              <p className="small muted">
                Follow local public-health advisories and individual clinical
                advice when planning activities.
              </p>
              <a
                className="text-link"
                href="https://cpcb.nic.in/"
                target="_blank"
                rel="noreferrer"
              >
                CPCB official information ↗
              </a>
            </article>
            <SectionLink href="/analytics">
              Explore the historical evidence
            </SectionLink>
          </div>
        </Panel>
      </div>
    </>
  );
}

type LocalRule = {
  id: string;
  locationId: string;
  locationName: string;
  pollutant: Pollutant;
  threshold: number;
  createdAt: string;
};
const ruleKey = "aerosense-browser-rules-v1";
export function BrowserAlerts() {
  const { location } = useApp();
  const [rules, setRules] = useState<LocalRule[]>([]);
  const [ready, setReady] = useState(false);
  const [pollutant, setPollutant] = useState<Pollutant>("pm25");
  const [threshold, setThreshold] = useState("60");
  const [message, setMessage] = useState("");
  useEffect(() => {
    queueMicrotask(() => {
      try {
        const parsed: unknown = JSON.parse(
          browserStorage.getItem(ruleKey) ?? "[]",
        );
        if (Array.isArray(parsed))
          setRules(
            parsed
              .filter(
                (r): r is LocalRule =>
                  !!r &&
                  typeof r.id === "string" &&
                  typeof r.locationId === "string" &&
                  typeof r.locationName === "string" &&
                  pollutants.some((p) => p.code === r.pollutant) &&
                  Number.isFinite(r.threshold) &&
                  r.threshold >= 0 &&
                  typeof r.createdAt === "string",
              )
              .slice(0, 50),
          );
      } catch {
        /* Invalid local settings never block exploration. */
      }
      setReady(true);
    });
  }, []);
  const data = useResource(
    location ? `browser-alerts:${location.id}` : null,
    () => api.current(location!.id, "modelled_estimate"),
  );
  const save = (next: LocalRule[]) => {
    setRules(next);
    browserStorage.setItem(ruleKey, JSON.stringify(next));
  };
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const n = Number(threshold);
    if (
      !location ||
      !threshold.trim() ||
      !Number.isFinite(n) ||
      n < 0 ||
      n > 100000 ||
      rules.length >= 50
    ) {
      setMessage(
        "Choose a location and a threshold between 0 and 100000. Up to 50 rules can be saved.",
      );
      return;
    }
    if (
      rules.some(
        (r) =>
          r.locationId === location.id &&
          r.pollutant === pollutant &&
          r.threshold === n,
      )
    ) {
      setMessage("That rule is already saved.");
      return;
    }
    save([
      ...rules,
      {
        id: crypto.randomUUID(),
        locationId: location.id,
        locationName: location.name,
        pollutant,
        threshold: n,
        createdAt: new Date().toISOString(),
      },
    ]);
    setMessage(
      "Rule saved in this browser. It is evaluated only while this page is open or refreshed.",
    );
  };
  return (
    <>
      <PageTitle
        title="Pollution Alerts & Threshold Rules"
        eyebrow="YOUR ENVIRONMENTAL WATCH"
        description="Set personal concentration thresholds and check them against genuine current estimates."
      />
      <Scope source={false} />
      <Notice>
        Browser-only watchlist · no account, background monitoring, email or
        push delivery. Rules stay on this device. Thresholds are your own
        comparisons, not health limits or AQI categories.
      </Notice>
      <div className="grid-equal mt">
        <Panel
          title="Create Alert Rule"
          action={<Bell size={18} className="green" />}
        >
          <form className="panel-body form-stack" onSubmit={submit}>
            <p className="small muted">
              Location:{" "}
              <strong>{location?.name ?? "Choose a city above"}</strong>
            </p>
            <div>
              <label htmlFor="watch-pollutant">Pollutant</label>
              <select
                id="watch-pollutant"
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
              <label htmlFor="watch-threshold">
                Threshold ({pollutant === "co" ? "mg/m³" : "µg/m³"})
              </label>
              <input
                id="watch-threshold"
                type="number"
                required
                min="0"
                max="100000"
                step="any"
                value={threshold}
                onChange={(e) => setThreshold(e.target.value)}
              />
            </div>
            <button className="button" disabled={!ready || !location}>
              Save browser alert
            </button>
            {message && (
              <p role="status" className="small muted">
                {message}
              </p>
            )}
          </form>
        </Panel>
        <Panel
          title="Current threshold comparison"
          action={
            <button
              className="button secondary"
              onClick={data.reload}
              disabled={data.loading}
            >
              <RefreshCw size={14} />
              Check now
            </button>
          }
        >
          {data.loading || data.error ? (
            <State
              loading={data.loading}
              error={data.error}
              retry={data.reload}
            />
          ) : (
            <div className="panel-body">
              <div className="summary-row">
                <span>
                  {pollutants.find((p) => p.code === pollutant)?.label}
                </span>
                <strong>
                  {number(
                    latest(data.result?.data.measurements ?? [], pollutant)
                      ?.value,
                  )}{" "}
                  {pollutant === "co" ? "mg/m³" : "µg/m³"}
                </strong>
              </div>
              <p className="small muted mt">
                Compare your chosen threshold of {number(Number(threshold))}{" "}
                with the latest available grid estimate. Saved rules below show
                their evaluated state for the selected city.
              </p>
              <SectionLink href="/forecast">
                Review the coming 72 hours
              </SectionLink>
            </div>
          )}
        </Panel>
      </div>
      <Panel className="mt" title={`Saved browser rules · ${rules.length}`}>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>LOCATION</th>
                <th>POLLUTANT</th>
                <th>THRESHOLD</th>
                <th>EVIDENCE</th>
                <th>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {rules.map((r) => {
                const reading =
                  r.locationId === location?.id && !data.error
                    ? latest(data.result?.data.measurements ?? [], r.pollutant)
                    : undefined;
                return (
                  <tr key={r.id}>
                    <td>{r.locationName}</td>
                    <td>
                      {pollutants.find((p) => p.code === r.pollutant)?.label}
                    </td>
                    <td>
                      {number(r.threshold)}{" "}
                      {r.pollutant === "co" ? "mg/m³" : "µg/m³"}
                    </td>
                    <td>
                      <Badge
                        tone={
                          reading?.value != null && reading.value >= r.threshold
                            ? "amber"
                            : "cyan"
                        }
                      >
                        {reading?.value == null
                          ? "Select this city to check"
                          : `${number(reading.value)} · ${reading.value >= r.threshold ? "Threshold reached" : "Below threshold"}`}
                      </Badge>
                      {reading && (
                        <p className="small muted">
                          {time(reading.observed_at, location?.timezone)}
                        </p>
                      )}
                    </td>
                    <td>
                      <button
                        className="button secondary"
                        onClick={() => save(rules.filter((x) => x.id !== r.id))}
                        aria-label={`Delete ${r.locationName} ${r.pollutant} rule`}
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                );
              })}
              {!rules.length && (
                <tr>
                  <td colSpan={5}>
                    Your live comparison above is ready. Save your first rule to
                    build a personal watchlist; no rules are created without
                    your choice.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Panel>
    </>
  );
}

export function BrowserPreferences() {
  const {
    location,
    locations,
    selectLocation,
    theme,
    toggleTheme,
    askForLocation,
  } = useApp();
  const [message, setMessage] = useState("");
  return (
    <>
      <PageTitle
        title="Your personal workspace"
        eyebrow="PROFILE & PREFERENCES"
        description="Personalise this browser, choose your home city, and control location access."
      />
      <div className="grid-equal">
        <Panel
          title="Location & appearance"
          action={<Settings2 size={18} className="green" />}
        >
          <div className="panel-body form-stack">
            <div>
              <label htmlFor="browser-home-city">Selected city</label>
              <select
                id="browser-home-city"
                value={location?.id ?? ""}
                onChange={(e) => selectLocation(e.target.value)}
              >
                {location?.id.startsWith("point:") && (
                  <option value={location.id}>
                    Current location · temporary
                  </option>
                )}
                {locations.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name}, {l.country_code}
                  </option>
                ))}
              </select>
            </div>
            <button
              className="button"
              disabled={!location || location.id.startsWith("point:")}
              onClick={() => {
                browserStorage.setItem("aerosense-home-city", location!.id);
                setMessage(
                  `Home city saved: ${location!.name}. Applies on your next visit in this browser.`,
                );
              }}
            >
              Save home city
            </button>
            <button className="button secondary" onClick={askForLocation}>
              <MapPin size={15} />
              Use my current location
            </button>
            <div className="summary-row">
              <span>Appearance</span>
              <button className="button secondary" onClick={toggleTheme}>
                {theme === "dark"
                  ? "Switch to light mode"
                  : "Switch to dark mode"}
              </button>
            </div>
            {message && (
              <p role="status" className="small muted">
                {message}
              </p>
            )}
          </div>
        </Panel>
        <Panel
          title="Your privacy, clearly explained"
          action={<ShieldCheck size={18} className="cyan-text" />}
        >
          <div className="panel-body form-stack">
            <div className="summary-row">
              <span>Workspace</span>
              <Badge>Personal browser</Badge>
            </div>
            <div className="summary-row">
              <span>Location permission</span>
              <strong>Requested only on your choice</strong>
            </div>
            <div className="summary-row">
              <span>Device coordinates</span>
              <strong>Rounded before transmission</strong>
            </div>
            <p className="small muted">
              This is a local workspace, not a signed-in account. Home city,
              appearance and watchlist rules are stored by this browser. They do
              not sync between devices. Device coordinates remain temporary;
              provider queries may be logged by infrastructure.
            </p>
            <button
              className="button secondary"
              onClick={() => {
                browserStorage.removeItem("aerosense-home-city");
                browserStorage.removeItem(ruleKey);
                setMessage(
                  "Saved home city and browser watchlist removed. Reload any open alert tab to see the reset.",
                );
              }}
            >
              Clear local city & alert settings
            </button>
            <SectionLink href="/alerts">
              Manage your browser watchlist
            </SectionLink>
          </div>
        </Panel>
      </div>
      <div className="mt">
        <EnvironmentalBrief />
      </div>
    </>
  );
}

export function PublicOperations() {
  const { location, locations } = useApp();
  const data = useResource(location ? `public-ops:${location.id}` : null, () =>
    api.current(location!.id, "modelled_estimate"),
  );
  const health = useResource("public-ops-health", api.health);
  const download = () => {
    const blob = new Blob(
      [
        JSON.stringify(
          {
            checked_at: new Date().toISOString(),
            health: health.result,
            current: data.result,
          },
          null,
          2,
        ),
      ],
      { type: "application/json" },
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "aerosense-provider-diagnostics.json";
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <>
      <PageTitle
        title="System Operations & Admin Console"
        eyebrow="PUBLIC SERVICE DIAGNOSTICS"
        description="Inspect real request outcomes, provider provenance and available platform capabilities."
        action={
          <button
            className="button secondary"
            onClick={() => {
              data.reload();
              health.reload();
            }}
          >
            <RefreshCw size={14} />
            Refresh diagnostics
          </button>
        }
      />
      <div className="grid-equal mb">
        <article className="panel info-card">
          <h3>{locations.length} cities ready</h3>
          <p>Verified geographic metadata with worldwide remote search.</p>
        </article>
        <article className="panel info-card">
          <h3>
            {data.result?.data.measurements.filter((r) => r.value !== null)
              .length ?? 0}{" "}
            pollutant values returned
          </h3>
          <p>
            {location?.name} · current request evidence, not a database
            ingestion count.
          </p>
        </article>
        <article className="panel info-card">
          <h3>
            {data.result?.data.weather.filter((r) => r.value !== null).length ??
              0}{" "}
            weather values returned
          </h3>
          <p>Temperature, humidity and wind, with provider timestamps.</p>
        </article>
      </div>
      <Panel
        title="Environmental Data Retrieval Logs"
        action={<Badge tone="cyan">Public read-only view</Badge>}
      >
        {data.loading || data.error ? (
          <State
            loading={data.loading}
            error={data.error}
            retry={data.reload}
          />
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>VARIABLE</th>
                  <th>VALUE</th>
                  <th>VALID TIME</th>
                  <th>RETRIEVED</th>
                  <th>SOURCE</th>
                </tr>
              </thead>
              <tbody>
                {[
                  ...(data.result?.data.measurements ?? []),
                  ...(data.result?.data.weather ?? []),
                ].map((r) => (
                  <tr key={r.variable}>
                    <td>{r.variable.replaceAll("_", " ")}</td>
                    <td>
                      {number(r.value)} {r.unit}
                    </td>
                    <td>{time(r.observed_at, location?.timezone)}</td>
                    <td>
                      {time(r.provenance.retrieved_at, location?.timezone)}
                    </td>
                    <td>{r.provenance.source_name}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      <div className="grid-equal mt">
        <Panel title="Deployment capabilities">
          <div className="panel-body form-stack">
            <p>
              Environment mode:{" "}
              <strong>
                {health.result?.data.status.replaceAll("_", " ") ??
                  (health.error ? "Request failed" : "Checking…")}
              </strong>
            </p>
            <p className="small muted">
              Live provider queries, environmental history, external forecasts,
              published research reports and browser settings are available
              here. Private administrative changes require the authenticated
              backend; this diagnostics view grants no administrator privileges.
            </p>
            <button
              className="button secondary"
              disabled={!data.result || !health.result}
              onClick={download}
            >
              <Download size={15} />
              Export diagnostics JSON
            </button>
          </div>
        </Panel>
        <Panel title="Operational boundaries">
          <div className="panel-body form-stack">
            <p className="small muted">
              Public queries are cached briefly to reduce duplicate upstream
              requests. Source retrieval times remain attached to cached
              readings. A provider outage is reported without replacement
              values.
            </p>
            <p className="small muted">
              No hosted PostgreSQL, ingestion worker, account service or live
              model inference is implied by this public frontend. Browser
              watchlists are evaluated on demand.
            </p>
            <SectionLink href="/models">
              Inspect verified research reports
            </SectionLink>
          </div>
        </Panel>
      </div>
    </>
  );
}
