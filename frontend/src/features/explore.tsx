"use client";
import { CityComparison } from "@/components/stitch-panels";
import { EnvironmentalBrief } from "./public-workspace";
import dynamic from "next/dynamic";
import { useState } from "react";
import { ArrowRight, MapPin, Search } from "lucide-react";
import { api } from "@/lib/api";
import type { Candidate } from "@/lib/types";
import { useResource } from "@/lib/use-resource";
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
const LocationMap = dynamic(() => import("@/components/location-map"), {
  ssr: false,
  loading: () => <State loading />,
});
export function Explore() {
  const { location, addLocation, locations, selectLocation, publicMode } =
    useApp();
  const [term, setTerm] = useState("");
  const [country, setCountry] = useState("IN");
  const [results, setResults] = useState<Candidate[]>([]);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");
  const [searched, setSearched] = useState(false);
  const [resolving, setResolving] = useState<number | null>(null);
  const stations = useResource(
    location ? `stations:${location.id}` : null,
    () => api.stations(location!.id),
  );
  const config = useResource("map-config", api.mapConfig);
  const search = async (e: React.FormEvent) => {
    e.preventDefault();
    if (term.trim().length < 2) return;
    setSearching(true);
    setError("");
    setResults([]);
    try {
      const r = await api.search(term.trim(), country);
      setResults(r.data);
      setSearched(true);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSearching(false);
    }
  };
  const choose = async (c: Candidate) => {
    setResolving(c.provider_id);
    setError("");
    try {
      const r = await api.resolve(c.provider_id);
      addLocation(r.data);
      setResults([]);
      setSearched(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setResolving(null);
    }
  };
  return (
    <>
      <PageTitle
        title="Location Explorer & Station Map"
        eyebrow="LOCATION EXPLORER"
        description="Find your place in the atmosphere. Search Indian cities and inspect verified station coverage."
      />
      <Scope source={false} />
      <div className="grid-2">
        <div className="stack">
          <Panel
            title={
              location
                ? `${location.name} · geographical overview`
                : "Explore India"
            }
            action={<Badge tone="cyan">OpenStreetMap</Badge>}
          >
            {config.loading || config.error ? (
              <State
                loading={config.loading}
                error={config.error}
                retry={config.reload}
              />
            ) : config.result ? (
              <LocationMap
                location={location}
                stations={stations.result?.data ?? []}
                config={config.result.data}
              />
            ) : (
              <State />
            )}
            <div className="panel-body mt">
              <Notice>
                Markers identify geographic selections or verified station
                metadata. AQI markers are withheld because no eligible AQI is
                available. Selecting a city does not create measurements or
                trigger ingestion.
              </Notice>
            </div>
          </Panel>
          {stations.error && (
            <Notice tone="amber">
              Station metadata failed to load: {stations.error.message}
            </Notice>
          )}
        </div>
        <div className="stack">
          <Panel
            title="Find a location"
            action={<Search size={16} className="muted" />}
          >
            <div className="panel-body">
              <form className="search-form" onSubmit={search}>
                <label className="sr-only" htmlFor="city-country">
                  City search region
                </label>
                <select
                  id="city-country"
                  value={country}
                  onChange={(e) => setCountry(e.target.value)}
                >
                  <option value="IN">India</option>
                  <option value="ALL">Worldwide</option>
                  <option value="US">United States</option>
                  <option value="GB">United Kingdom</option>
                  <option value="AU">Australia</option>
                  <option value="SG">Singapore</option>
                  <option value="AE">UAE</option>
                </select>
                <label className="sr-only" htmlFor="location-search">
                  {country === "IN"
                    ? "Search Indian cities"
                    : "Search cities worldwide"}
                </label>
                <input
                  id="location-search"
                  placeholder={
                    country === "IN"
                      ? "Search any Indian city…"
                      : "Search cities worldwide…"
                  }
                  minLength={2}
                  maxLength={100}
                  value={term}
                  onChange={(e) => setTerm(e.target.value)}
                  required
                />
                <button className="button" type="submit" disabled={searching}>
                  {searching ? "Searching…" : <Search size={16} />}
                  <span className="sr-only">Search</span>
                </button>
              </form>
              {error && (
                <p role="alert" className="form-error mb">
                  {error}
                </p>
              )}
              <ul className="search-results">
                {results.map((c) => (
                  <li key={c.provider_id}>
                    <button
                      onClick={() => void choose(c)}
                      disabled={resolving !== null}
                    >
                      <span>
                        {c.name}
                        <small>
                          {c.region ?? c.country_code} · {c.latitude.toFixed(3)}
                          , {c.longitude.toFixed(3)}
                        </small>
                      </span>
                      {resolving === c.provider_id ? (
                        "Selecting…"
                      ) : (
                        <ArrowRight size={15} />
                      )}
                    </button>
                  </li>
                ))}
              </ul>
              {searched && !results.length && (
                <p className="small muted">
                  No matching locations found. Try another name or region.
                </p>
              )}
              <p className="small muted mt">
                Search: Open-Meteo / GeoNames. Location results are geography,
                not monitoring sites.
              </p>
              <div className="city-directory">
                <h3>Explore more cities</h3>
                <p className="small muted">
                  India first. A world of atmospheric context.
                </p>
                <div className="city-chip-grid">
                  {locations
                    .filter((l) => !l.id.startsWith("point:"))
                    .map((l) => (
                      <button
                        key={l.id}
                        className={
                          l.id === location?.id
                            ? "city-chip selected"
                            : "city-chip"
                        }
                        onClick={() => selectLocation(l.id)}
                        aria-pressed={l.id === location?.id}
                      >
                        <MapPin size={13} />
                        <span>
                          {l.name}
                          <small>{l.country_code}</small>
                        </span>
                      </button>
                    ))}
                </div>
              </div>
            </div>
          </Panel>
          <Panel
            title="Selected location"
            action={<MapPin size={16} className="green" />}
          >
            <div className="panel-body">
              <div className="summary-row">
                <span>City</span>
                <strong>{location?.name ?? "Not selected"}</strong>
              </div>
              <div className="summary-row">
                <span>Coordinates</span>
                <strong>
                  {location
                    ? `${location.latitude.toFixed(4)}, ${location.longitude.toFixed(4)}`
                    : "—"}
                </strong>
              </div>
              <div className="summary-row">
                <span>Timezone</span>
                <strong>{location?.timezone ?? "—"}</strong>
              </div>
              <div className="summary-row">
                <span>Verified stations</span>
                <strong>
                  {stations.loading
                    ? "Loading…"
                    : stations.error
                      ? "Unavailable"
                      : (stations.result?.data.length ?? 0)}
                </strong>
              </div>
              <div className="mt">
                <SectionLink href="/dashboard">
                  View environmental overview
                </SectionLink>
              </div>
            </div>
          </Panel>
        </div>
      </div>
      {publicMode ? (
        <div className="mt">
          <EnvironmentalBrief />
        </div>
      ) : (
        <Panel
          className="mt"
          title="Verified monitoring stations"
          action={<Badge>Metadata only</Badge>}
        >
          {stations.loading || stations.error ? (
            <State
              loading={stations.loading}
              error={stations.error}
              retry={stations.reload}
            />
          ) : stations.result?.data.length ? (
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>STATION</th>
                    <th>OPERATOR</th>
                    <th>COORDINATES</th>
                    <th>STATUS</th>
                  </tr>
                </thead>
                <tbody>
                  {stations.result.data.map((s) => (
                    <tr key={s.id}>
                      <td>{s.name}</td>
                      <td>{s.operator ?? "Not supplied"}</td>
                      <td>
                        {s.latitude.toFixed(4)}, {s.longitude.toFixed(4)}
                      </td>
                      <td>
                        <Badge>{s.active ? "Active" : "Inactive"}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <State
              title="No verified monitoring stations"
              description="No station metadata is stored for this location. Modelled grid estimates may still be available separately."
            />
          )}
        </Panel>
      )}
      <CityComparison />
    </>
  );
}
