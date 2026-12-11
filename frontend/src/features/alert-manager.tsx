"use client";
import { BrowserAlerts } from "./public-workspace";
import { useEffect, useState } from "react";
import { Bell, RefreshCw, Pencil, Trash2 } from "lucide-react";
import { useApp } from "@/components/providers";
import { Badge, Notice, PageTitle, Panel, State } from "@/components/ui";
import { api } from "@/lib/api";
import { kindLabel, number, pollutants, time } from "@/lib/data";
import type { Alert, AlertWrite } from "@/lib/types";
import { useResource } from "@/lib/use-resource";
import { SignInPanel } from "./account";

function payload(row: Alert): AlertWrite {
  return {
    location_id: row.location_id,
    metric: row.metric as AlertWrite["metric"],
    threshold: row.threshold,
    data_kind: row.data_kind as AlertWrite["data_kind"],
    channel: "in_app",
    cooldown_minutes: row.cooldown_minutes,
    enabled: row.enabled,
  };
}
function ConnectedAlertManager() {
  const { user, authReady, locations, location, kind, preferences } = useApp();
  const alerts = useResource(user ? `alerts:${user.id}` : null, api.alerts);
  const history = useResource(user ? `alert-history:${user.id}` : null, () =>
    api.alertHistory(),
  );
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState<AlertWrite | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [pendingDelete, setPendingDelete] = useState<string | null>(null);
  const reloadRules = alerts.reload;
  const reloadEvents = history.reload;
  useEffect(() => {
    if (!user || !authReady) return;
    let cancelled = false;
    const check = async () => {
      if (document.visibilityState !== "visible") return;
      try {
        await api.evaluateAlerts();
        if (!cancelled) {
          reloadRules();
          reloadEvents();
        }
      } catch (error) {
        if (!cancelled)
          setError(`Automatic alert check: ${(error as Error).message}`);
      }
    };
    void check();
    const timer = window.setInterval(() => void check(), 60000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [user, authReady, reloadRules, reloadEvents]);
  const refresh = () => {
    alerts.reload();
    history.reload();
  };
  const begin = () => {
    setEditing(null);
    setDraft({
      location_id:
        location && !location.id.startsWith("point:")
          ? location.id
          : (locations.find((l) => !l.id.startsWith("point:"))?.id ?? ""),
      metric: "aqi",
      threshold: 100,
      data_kind: kind,
      channel: "in_app",
      cooldown_minutes: 60,
      enabled: true,
    });
    setError("");
    setMessage("");
  };
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft) return;
    if (
      !draft.location_id ||
      !Number.isFinite(draft.threshold) ||
      draft.threshold < 0 ||
      (draft.metric === "aqi" && draft.threshold > 500) ||
      !Number.isInteger(draft.cooldown_minutes) ||
      draft.cooldown_minutes < 15 ||
      draft.cooldown_minutes > 10080
    ) {
      setError(
        "Choose a location, a valid nonnegative threshold and a cooldown between 15 and 10080 minutes. AQI must be at most 500.",
      );
      return;
    }
    setBusy(true);
    setError("");
    try {
      if (editing) await api.updateAlert(editing, draft);
      else await api.createAlert(draft);
      setDraft(null);
      setEditing(null);
      setMessage(
        "Alert rule saved. No notification is implied until eligible evidence crosses the threshold.",
      );
      refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const toggle = async (row: Alert) => {
    setBusy(true);
    setError("");
    try {
      await api.updateAlert(row.id, { ...payload(row), enabled: !row.enabled });
      refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const remove = async (id: string) => {
    setBusy(true);
    setError("");
    try {
      await api.deleteAlert(id);
      setPendingDelete(null);
      setMessage("Rule deleted. Its genuine event history is retained.");
      refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const evaluate = async () => {
    setBusy(true);
    setError("");
    try {
      const result = await api.evaluateAlerts();
      const waiting = result.data.rules.filter((r) => r.status === "waiting");
      const triggered = result.data.rules.filter(
        (r) => r.status === "triggered",
      );
      setMessage(
        `${triggered.length} new in-app event(s). ${waiting.length} rule(s) waiting for compatible fresh evidence.${waiting.length ? " Reasons: " + [...new Set(waiting.map((r) => r.reason))].join(", ").toLowerCase().replaceAll("_", " ") : ""}`,
      );
      history.reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <PageTitle
        title="Pollution Alerts & Threshold Rules"
        eyebrow="ALERTS & NOTIFICATIONS"
        description="Manage your own threshold rules and inspect genuine in-app alert evidence."
        action={
          user ? (
            <button className="button secondary" onClick={refresh}>
              <RefreshCw size={14} />
              Refresh alerts
            </button>
          ) : undefined
        }
      />
      {!authReady ? (
        <Panel>
          <State loading />
        </Panel>
      ) : !user ? (
        <div className="grid-equal">
          <SignInPanel />
          <article className="panel info-card">
            <span className="feature-icon">
              <Bell size={22} />
            </span>
            <h3>Your alerts are private.</h3>
            <p>
              Sign in to create and manage your own rules. No sample alerts or
              fictional notifications are shown.
            </p>
          </article>
        </div>
      ) : (
        <>
          <div className="filters">
            <button
              className="button"
              onClick={begin}
              disabled={busy || !locations.length}
            >
              Create alert
            </button>
            <button
              className="button secondary"
              onClick={() => void evaluate()}
              disabled={busy}
            >
              Evaluate now
            </button>
          </div>
          {error && (
            <p role="alert" className="form-error mb">
              {error}
            </p>
          )}
          {message && (
            <div className="mb">
              <Notice>{message}</Notice>
            </div>
          )}
          {draft && (
            <Panel
              className="mb"
              title={editing ? "Edit alert rule" : "Create an alert rule"}
              action={<Badge tone="cyan">In-app only</Badge>}
            >
              <form className="panel-body form-stack" onSubmit={save}>
                <div className="grid-equal">
                  <div>
                    <label htmlFor="alert-location">Alert location</label>
                    <select
                      id="alert-location"
                      required
                      value={draft.location_id}
                      onChange={(e) =>
                        setDraft({ ...draft, location_id: e.target.value })
                      }
                    >
                      <option value="" disabled>
                        Choose a location
                      </option>
                      {locations
                        .filter((l) => !l.id.startsWith("point:"))
                        .map((l) => (
                          <option key={l.id} value={l.id}>
                            {l.name}
                          </option>
                        ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="alert-metric">Alert metric</label>
                    <select
                      id="alert-metric"
                      value={draft.metric}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          metric: e.target.value as AlertWrite["metric"],
                        })
                      }
                    >
                      <option value="aqi">
                        AQI · eligible CPCB profile only
                      </option>
                      {pollutants.map((p) => (
                        <option key={p.code} value={p.code}>
                          {p.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="alert-threshold">
                      Threshold ·{" "}
                      {draft.metric === "aqi"
                        ? "index"
                        : draft.metric === "co"
                          ? "mg/m³"
                          : "µg/m³"}
                    </label>
                    <input
                      id="alert-threshold"
                      type="number"
                      min={0}
                      max={draft.metric === "aqi" ? 500 : undefined}
                      step="any"
                      required
                      value={
                        Number.isNaN(draft.threshold) ? "" : draft.threshold
                      }
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          threshold:
                            e.target.value === ""
                              ? NaN
                              : Number(e.target.value),
                        })
                      }
                    />
                  </div>
                  <div>
                    <label htmlFor="alert-kind">Evidence data kind</label>
                    <select
                      id="alert-kind"
                      value={draft.data_kind}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          data_kind: e.target.value as AlertWrite["data_kind"],
                        })
                      }
                    >
                      <option value="station_observation">
                        Station observation
                      </option>
                      <option value="modelled_estimate">
                        Modelled estimate
                      </option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="alert-cooldown">Cooldown · minutes</label>
                    <input
                      id="alert-cooldown"
                      required
                      type="number"
                      min={15}
                      max={10080}
                      step={1}
                      value={draft.cooldown_minutes}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          cooldown_minutes: Number(e.target.value),
                        })
                      }
                    />
                  </div>
                  <div>
                    <label htmlFor="alert-enabled">Rule state</label>
                    <select
                      id="alert-enabled"
                      value={String(draft.enabled)}
                      onChange={(e) =>
                        setDraft({
                          ...draft,
                          enabled: e.target.value === "true",
                        })
                      }
                    >
                      <option value="true">Enabled</option>
                      <option value="false">Disabled</option>
                    </select>
                  </div>
                </div>
                {draft.metric === "aqi" && (
                  <Notice tone="amber">
                    Saving an AQI rule does not generate an index. Evaluation
                    requires compatible, fresh, persisted CPCB-profile AQI
                    results. Current modelled samples do not meet the averaging
                    requirements, so this rule may honestly wait without events.
                  </Notice>
                )}
                <div className="filters">
                  <button className="button" type="submit" disabled={busy}>
                    {busy ? "Saving…" : "Save alert rule"}
                  </button>
                  <button
                    className="button secondary"
                    type="button"
                    onClick={() => setDraft(null)}
                    disabled={busy}
                  >
                    Cancel
                  </button>
                </div>
              </form>
            </Panel>
          )}
          <Panel
            title="Your alert rules"
            action={
              <Badge>{alerts.result?.data.length ?? "—"} stored rules</Badge>
            }
          >
            {alerts.loading || alerts.error ? (
              <State
                loading={alerts.loading}
                error={alerts.error}
                retry={alerts.reload}
              />
            ) : alerts.result?.data.length ? (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>LOCATION / CONDITION</th>
                      <th>EVIDENCE</th>
                      <th>STATE</th>
                      <th>ACTIONS</th>
                    </tr>
                  </thead>
                  <tbody>
                    {alerts.result.data.map((a) => (
                      <tr key={a.id}>
                        <td>
                          <strong>
                            {locations.find((l) => l.id === a.location_id)
                              ?.name ?? a.location_id}
                          </strong>
                          <p className="small muted">
                            {a.metric.toUpperCase()} ≥ {number(a.threshold)}{" "}
                            {a.unit} · {a.cooldown_minutes} min cooldown
                          </p>
                        </td>
                        <td>{kindLabel(a.data_kind)}</td>
                        <td>
                          <Badge tone={a.enabled ? "green" : "neutral"}>
                            {a.enabled ? "Enabled" : "Disabled"}
                          </Badge>
                        </td>
                        <td>
                          <div className="flex gap-2">
                            <button
                              className="button secondary"
                              disabled={busy}
                              onClick={() => {
                                setEditing(a.id);
                                setDraft(payload(a));
                                setError("");
                              }}
                            >
                              <Pencil size={12} />
                              Edit
                            </button>
                            <button
                              className="button secondary"
                              disabled={busy}
                              onClick={() => void toggle(a)}
                            >
                              {a.enabled ? "Disable" : "Enable"}
                            </button>
                            <button
                              className="icon-button"
                              aria-label={`Delete ${a.metric.toUpperCase()} alert`}
                              disabled={busy}
                              onClick={() => setPendingDelete(a.id)}
                            >
                              <Trash2 size={15} />
                            </button>
                          </div>
                          {pendingDelete === a.id && (
                            <div className="mt flex gap-2">
                              <button
                                className="button secondary"
                                disabled={busy}
                                onClick={() => void remove(a.id)}
                              >
                                Confirm delete
                              </button>
                              <button
                                className="text-button"
                                onClick={() => setPendingDelete(null)}
                              >
                                Cancel deletion
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <State
                title="No alert rules yet"
                description="Create a rule for a stored location. A rule is separate from a triggered event."
              />
            )}
          </Panel>
          <Panel
            className="mt"
            title="Alert history"
            action={<Badge>Genuine in-app events</Badge>}
          >
            {history.loading || history.error ? (
              <State
                loading={history.loading}
                error={history.error}
                retry={history.reload}
              />
            ) : history.result?.data.length ? (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>
                        TRIGGERED · {preferences?.timezone ?? "Asia/Kolkata"}
                      </th>
                      <th>CONDITION</th>
                      <th>SOURCE / SAMPLE</th>
                      <th>DELIVERY</th>
                    </tr>
                  </thead>
                  <tbody>
                    {history.result.data.map((event) => (
                      <tr key={event.id}>
                        <td>
                          {time(event.triggered_at, preferences?.timezone)}
                        </td>
                        <td>
                          {String(event.evidence.metric)} ·{" "}
                          {String(event.evidence.value)}{" "}
                          {String(event.evidence.unit)} ≥{" "}
                          {String(event.evidence.threshold)}
                        </td>
                        <td>
                          {kindLabel(String(event.evidence.kind))}
                          <p className="small muted">
                            {time(
                              String(event.evidence.sample_at),
                              preferences?.timezone,
                            )}
                          </p>
                        </td>
                        <td>
                          {event.delivery_status === "sent"
                            ? "Available in this in-app history"
                            : (event.delivery_status ?? "Not recorded")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <State
                title="No triggered events"
                description="No eligible threshold crossing has been recorded. Missing AQI or provider failures never create fictional history."
              />
            )}
          </Panel>
        </>
      )}
      <div className="mt">
        <Notice>
          Threshold crossings require two compatible samples, freshness and
          cooldown checks. Repeated evaluation is deduplicated. In-app history
          is available; email and browser push are not enabled. Rules are
          checked automatically every minute while this page is visible.
          Evaluation is not continuous when this page is closed.
        </Notice>
      </div>
    </>
  );
}

export function AlertManager() {
  const { publicMode } = useApp();
  return publicMode ? <BrowserAlerts /> : <ConnectedAlertManager />;
}
