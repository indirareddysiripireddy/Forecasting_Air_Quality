"use client";
import Link from "next/link";
import {
  ArrowUpRight,
  AlertCircle,
  Database,
  LoaderCircle,
  MapPin,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Wind,
} from "lucide-react";
import { useApp } from "./providers";
import { kindLabel, time } from "@/lib/data";
import type { Meta } from "@/lib/types";

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link
      href="/"
      className="brand"
      aria-label={compact ? "AeroSense AI home" : undefined}
    >
      <span className="brand-mark">
        <Wind size={23} />
      </span>
      {!compact && (
        <span>
          AeroSense<span className="brand-ai">AI</span>
        </span>
      )}
    </Link>
  );
}
export function Badge({
  children,
  tone = "neutral",
}: {
  children: React.ReactNode;
  tone?: "green" | "cyan" | "amber" | "neutral";
}) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}
export function Panel({
  title,
  eyebrow,
  action,
  children,
  className = "",
}: {
  title?: string;
  eyebrow?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      {(title || action) && (
        <div className="panel-head">
          <div>
            {eyebrow && <span className="eyebrow">{eyebrow}</span>}
            <h2>{title}</h2>
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}
export function PageTitle({
  eyebrow = "ENVIRONMENTAL INTELLIGENCE",
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="page-title">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>
          {title}
          <span className="title-dot">.</span>
        </h1>
        <p>{description}</p>
      </div>
      {action}
    </div>
  );
}
export function State({
  loading,
  error,
  title = "No data available",
  description = "Select a location with stored data, or check back after ingestion.",
  retry,
}: {
  loading?: boolean;
  error?: Error | null;
  title?: string;
  description?: string;
  retry?: () => void;
}) {
  return (
    <div
      className={`state ${loading ? "loading-state" : ""}`}
      role={error ? "alert" : "status"}
    >
      {loading ? (
        <LoaderCircle className="spin" size={26} />
      ) : error ? (
        <AlertCircle size={26} />
      ) : (
        <Database size={26} />
      )}
      <h3>
        {loading
          ? "Retrieving environmental data"
          : error
            ? "Data could not be loaded"
            : title}
      </h3>
      <p>
        {loading
          ? "Connecting to the AeroSense API."
          : (error?.message ?? description)}
      </p>
      {error && retry && (
        <button className="button secondary" onClick={retry}>
          <RefreshCw size={14} />
          Try again
        </button>
      )}
    </div>
  );
}
export function Notice({
  children,
  tone = "neutral",
}: {
  children: React.ReactNode;
  tone?: "neutral" | "amber" | "cyan";
}) {
  return (
    <div className={`notice notice-${tone}`}>
      <ShieldCheck size={17} />
      <div>{children}</div>
    </div>
  );
}
export function MetaLine({ meta }: { meta: Meta | undefined }) {
  if (!meta) return null;
  return (
    <div className="meta-line">
      <span
        className={`status-dot ${meta.status === "stale" ? "amber" : ""}`}
      />
      <span>API status: {meta.status}</span>
      <span>Retrieved {time(meta.generated_at)}</span>
      {meta.warnings.length > 0 && (
        <span title={meta.warnings.join(", ")}>
          {meta.warnings
            .map((x) => x.toLowerCase().replaceAll("_", " "))
            .join(" · ")}
        </span>
      )}
    </div>
  );
}
export function Scope({ source = true }: { source?: boolean }) {
  const {
    locations,
    location,
    selectLocation,
    kind,
    setKind,
    locationError,
    loadingLocations,
    reloadLocations,
    askForLocation,
    locating,
    locationMessage,
  } = useApp();
  return (
    <div className="scope">
      <button
        className="button secondary location-trigger"
        onClick={askForLocation}
        disabled={locating}
      >
        <MapPin size={15} />
        {locating ? "Locating…" : "Use my location"}
      </button>
      <div className="select-wrap">
        <MapPin size={16} />
        <label className="sr-only" htmlFor="selected-location">
          Selected location
        </label>
        <select
          id="selected-location"
          value={location?.id ?? ""}
          onChange={(e) => selectLocation(e.target.value)}
          disabled={loadingLocations || !locations.length}
        >
          <option value="" disabled>
            {loadingLocations ? "Loading locations…" : "Choose a location"}
          </option>
          {locations.map((l) => (
            <option value={l.id} key={l.id}>
              {l.country_code === "ZZ"
                ? `${l.name} · ${l.latitude.toFixed(2)}, ${l.longitude.toFixed(2)}`
                : `${l.name}, ${l.country_code}`}
            </option>
          ))}
        </select>
      </div>
      {source && (
        <>
          <label className="sr-only" htmlFor="source-kind">
            Data source kind
          </label>
          <select
            id="source-kind"
            value={kind}
            onChange={(e) => setKind(e.target.value as typeof kind)}
          >
            <option value="modelled_estimate">Modelled estimates</option>
            <option value="station_observation">Station observations</option>
          </select>
          <Badge tone={kind === "station_observation" ? "green" : "cyan"}>
            {kindLabel(kind)}
          </Badge>
        </>
      )}
      {locationError && (
        <button className="text-button" onClick={() => void reloadLocations()}>
          Retry locations
        </button>
      )}
      {!loadingLocations && !locations.length && (
        <Link className="text-link" href="/explore">
          Find a location <ArrowUpRight size={14} />
        </Link>
      )}
      {locationMessage && (
        <p className="location-feedback" role="status">
          {locationMessage}
        </p>
      )}
    </div>
  );
}
export function SectionLink({
  href,
  children,
}: {
  href: string;
  children: React.ReactNode;
}) {
  return (
    <Link className="text-link" href={href}>
      {children}
      <ArrowUpRight size={14} />
    </Link>
  );
}
export function ResearchNotice() {
  return (
    <Notice tone="amber">
      <strong>Research, with context.</strong> Trained against modelled
      environmental history, not station ground truth. Historical publication
      availability is unverified. Some longer-lead models underperform naive
      benchmarks.
    </Notice>
  );
}
export function InsightIcon() {
  return (
    <span className="feature-icon">
      <Sparkles size={21} />
    </span>
  );
}
