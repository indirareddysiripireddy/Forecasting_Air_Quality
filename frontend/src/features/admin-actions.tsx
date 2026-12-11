"use client";
import { useRef, useState } from "react";
import { useApp } from "@/components/providers";
import { api } from "@/lib/api";
import { Notice, Panel } from "@/components/ui";
import type { IngestionWrite, TrainingRun } from "@/lib/types";
export function AdminActions({
  runs,
  updated,
}: {
  runs: TrainingRun[];
  updated: () => void;
}) {
  const { locations, location } = useApp();
  const [locationId, setLocationId] = useState(
    location?.id ?? locations[0]?.id ?? "",
  );
  const [provider, setProvider] = useState<IngestionWrite["provider"]>(
    "open_meteo_air_quality",
  );
  const datasets = [...new Set(runs.map((r) => r.dataset_version_id))];
  const [dataset, setDataset] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [jobId, setJobId] = useState("");
  const keys = useRef(new Map<string, string>());
  const key = (body: unknown) => {
    const signature = JSON.stringify(body);
    if (!keys.current.has(signature))
      keys.current.set(signature, crypto.randomUUID());
    return keys.current.get(signature)!;
  };
  const ingest = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    const body: IngestionWrite = {
      location_id: locationId,
      provider,
      past_days: 1,
      forecast_hours: 72,
      start: null,
      end: null,
    };
    try {
      const r = await api.enqueueIngestion(body, key(body));
      setJobId(r.data.id);
      setMessage(
        `Ingestion job ${r.data.id}: ${r.data.status}. The environmental worker processes this queue.`,
      );
      updated();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const train = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    const body = {
      dataset_version_id: dataset || datasets[0],
      targets: ["pm25" as const],
      horizons: [24],
      mode: "retrospective_research" as const,
    };
    try {
      const r = await api.enqueueTraining(body, key(body));
      setJobId(r.data.id);
      setMessage(
        `Training job ${r.data.id}: ${r.data.status}. Run the ML worker; no model is automatically promoted.`,
      );
      updated();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const check = async () => {
    setBusy(true);
    setError("");
    try {
      const r = await api.job(jobId);
      setMessage(
        `Job ${r.data.id}: ${r.data.status}${r.data.last_error ? " · " + r.data.last_error : ""}`,
      );
      updated();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <div className="grid-equal mt">
        <Panel title="Queue provider ingestion">
          <form className="panel-body form-stack" onSubmit={ingest}>
            <div>
              <label htmlFor="admin-location">Ingestion location</label>
              <select
                id="admin-location"
                required
                value={locationId}
                onChange={(e) => setLocationId(e.target.value)}
              >
                <option value="" disabled>
                  Select location
                </option>
                {locations.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="admin-provider">Provider</label>
              <select
                id="admin-provider"
                value={provider}
                onChange={(e) =>
                  setProvider(e.target.value as IngestionWrite["provider"])
                }
              >
                <option value="open_meteo_air_quality">
                  Open-Meteo air quality
                </option>
                <option value="open_meteo_weather">Open-Meteo weather</option>
                <option value="openaq">OpenAQ · access required</option>
                <option value="cpcb">CPCB · verified access required</option>
              </select>
            </div>
            <button
              className="button"
              disabled={busy || !locationId}
              type="submit"
            >
              Queue ingestion
            </button>
          </form>
        </Panel>
        <Panel title="Queue PM2.5 +24h research training">
          <form className="panel-body form-stack" onSubmit={train}>
            <div>
              <label htmlFor="admin-dataset">Existing dataset</label>
              <select
                id="admin-dataset"
                required
                value={dataset || datasets[0] || ""}
                onChange={(e) => setDataset(e.target.value)}
              >
                <option value="" disabled>
                  No dataset selected
                </option>
                {datasets.map((id) => (
                  <option key={id} value={id}>
                    {id}
                  </option>
                ))}
              </select>
            </div>
            <Notice>
              Runs the three baseline algorithms in retrospective research mode.
              Identical verified experiments may be reused. Other training
              scopes remain available through the authenticated API.
            </Notice>
            <button
              className="button secondary"
              disabled={busy || !datasets.length}
              type="submit"
            >
              Queue research training
            </button>
          </form>
        </Panel>
      </div>
      {error && (
        <p role="alert" className="form-error mt">
          {error}
        </p>
      )}
      {message && (
        <div className="mt">
          <Notice>{message}</Notice>
        </div>
      )}
      {jobId && (
        <button
          className="button secondary mt"
          onClick={() => void check()}
          disabled={busy}
        >
          Check queued job status
        </button>
      )}
    </>
  );
}
