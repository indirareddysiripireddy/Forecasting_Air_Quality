import type {
  Envelope,
  Location,
  Candidate,
  Kind,
  Pollutant,
  Current,
  Measurement,
  Station,
  ExternalForecast,
  Prediction,
  Model,
  Metric,
  Backtest,
  Provider,
  User,
  Preferences,
  Alert,
  Ingestion,
  MapConfig,
  AlertWrite,
  AlertEvent,
  EvaluationBatch,
  PreferenceWrite,
  RefreshBatch,
  PublicJob,
  SystemStatus,
  Audit,
  TrainingRun,
  TrainingWrite,
  IngestionWrite,
  Job,
} from "./types";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public requestId?: string,
    public details: { field: string; message: string }[] = [],
    public retryAfter?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}
let token: string | null = null; // Deliberately memory-only: never localStorage bearer tokens.
let sessionVersion = 0;
export const setAccessToken = (value: string | null, continuation = false) => {
  if (!continuation) sessionVersion++;
  token = value;
};
export const query = (
  values: Record<string, string | number | boolean | undefined>,
) => {
  const p = new URLSearchParams();
  Object.entries(values).forEach(([k, v]) => {
    if (v !== undefined && v !== "") p.set(k, String(v));
  });
  return p.toString();
};
const inFlightReads = new Map<string, Promise<Envelope<unknown>>>();
export function request<T>(
  path: string,
  init: RequestInit = {},
  attempt = 0,
): Promise<Envelope<T>> {
  const safeRead = (init.method ?? "GET").toUpperCase() === "GET";
  // Explicit abort signals retain their own lifetime; writes are never coalesced.
  if (!safeRead || init.signal || attempt > 0)
    return performRequest<T>(path, init, attempt);
  const scope = /^\/(users\/|alerts(?:\/|\?|$)|admin\/)/.test(path)
    ? String(sessionVersion)
    : "public";
  const key = JSON.stringify([
    scope,
    path,
    [...new Headers(init.headers).entries()],
  ]);
  const existing = inFlightReads.get(key);
  if (existing) return existing as Promise<Envelope<T>>;
  if (inFlightReads.size >= 200)
    inFlightReads.delete(inFlightReads.keys().next().value!);
  const pending = performRequest<T>(path, init, attempt).finally(() => {
    if (inFlightReads.get(key) === pending) inFlightReads.delete(key);
  });
  inFlightReads.set(key, pending);
  return pending;
}
async function performRequest<T>(
  path: string,
  init: RequestInit = {},
  attempt = 0,
): Promise<Envelope<T>> {
  const safeRead = (init.method ?? "GET").toUpperCase() === "GET";
  const version = sessionVersion;
  const privateScope = /^\/(users\/|alerts(?:\/|\?|$)|admin\/)/.test(path);
  const ensureSession = () => {
    if (privateScope && version !== sessionVersion)
      throw new ApiError(
        409,
        "SESSION_CHANGED",
        "Your session changed. Retry this action in the current account.",
      );
  };
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 25_000);
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.method && init.method !== "GET")
    headers.set("X-CSRF-Protection", "1");
  try {
    const res = await fetch(`/api/v1${path}`, {
      ...init,
      headers,
      credentials: "include",
      cache: "no-store",
      signal: init.signal
        ? AbortSignal.any([init.signal, controller.signal])
        : controller.signal,
    });
    const payload =
      res.status === 204
        ? {
            data: null,
            meta: {
              status: "available",
              warnings: [],
              generated_at: new Date().toISOString(),
              request_id: res.headers.get("x-request-id") ?? "",
              next_cursor: null,
            },
          }
        : await res.json().catch(() => null);
    ensureSession();
    if (!safeRead && res.ok) inFlightReads.clear();
    if (
      res.status === 401 &&
      token &&
      !path.startsWith("/auth/") &&
      attempt === 0
    ) {
      let refreshed;
      try {
        refreshed = await refreshSession();
      } catch {
        ensureSession();
        setAccessToken(null);
        if (typeof window !== "undefined")
          window.dispatchEvent(new Event("aerosense:session-expired"));
        throw new ApiError(
          401,
          "SESSION_EXPIRED",
          "Your session expired. Please sign in again.",
        );
      }
      ensureSession();
      setAccessToken(refreshed.data.access_token, true);
      return request<T>(path, init, 1);
    }
    const retryAfter = Number(res.headers.get("Retry-After") ?? 0);
    if (
      safeRead &&
      attempt < 2 &&
      [429, 502, 503, 504].includes(res.status) &&
      retryAfter <= 2
    ) {
      await new Promise((resolve) =>
        setTimeout(resolve, Math.max(retryAfter * 1000, 300 * 2 ** attempt)),
      );
      ensureSession();
      return request<T>(path, init, attempt + 1);
    }
    if (!res.ok)
      throw new ApiError(
        res.status,
        payload?.error?.code ?? "REQUEST_FAILED",
        payload?.error?.message ??
          `Request failed (${res.status}). Check the backend connection.`,
        payload?.request_id,
        payload?.error?.details ?? [],
        retryAfter || undefined,
      );
    if (!payload || !("data" in payload) || !payload.meta)
      throw new ApiError(
        502,
        "INVALID_RESPONSE",
        "The API returned an unexpected response.",
      );
    return payload as Envelope<T>;
  } catch (error) {
    ensureSession();
    if (error instanceof ApiError) throw error;
    if (safeRead && attempt < 1 && !init.signal?.aborted) {
      await new Promise((resolve) => setTimeout(resolve, 300));
      ensureSession();
      return request<T>(path, init, attempt + 1);
    }
    if (error instanceof Error && error.name === "AbortError")
      throw new ApiError(
        408,
        "TIMEOUT",
        "The request timed out. Please retry.",
      );
    throw new ApiError(
      503,
      "CONNECTION_FAILED",
      "Unable to connect to AeroSense API. Check that the backend is running.",
    );
  } finally {
    clearTimeout(timeout);
  }
}
export async function allPages<T>(
  path: string,
  params: Record<string, string | number | undefined> = {},
): Promise<Envelope<T[]>> {
  let cursor: string | undefined;
  const rows: T[] = [];
  let response: Envelope<T[]>;
  for (let page = 0; page < 100; page++) {
    response = await request<T[]>(
      `${path}?${query({ ...params, limit: 200, cursor })}`,
    );
    rows.push(...response.data);
    cursor = response.meta.next_cursor ?? undefined;
    if (!cursor) return { ...response, data: rows };
  }
  throw new ApiError(
    413,
    "RESULT_TOO_LARGE",
    "Result exceeds the browser limit. Narrow the filters before loading or exporting.",
  );
}
let refreshInFlight: Promise<
  Envelope<{ access_token: string; expires_in: number }>
> | null = null;
function refreshSession() {
  refreshInFlight ??= request<{ access_token: string; expires_in: number }>(
    "/auth/refresh",
    { method: "POST" },
  ).finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}
let mapConfigCache: { until: number; response: Envelope<MapConfig> } | null =
  null;
export const api = {
  currentLocation: (latitude: number, longitude: number, timezone: string) =>
    request<Location>("/locations/current", {
      method: "POST",
      body: JSON.stringify({
        latitude: Math.round(latitude * 100) / 100,
        longitude: Math.round(longitude * 100) / 100,
        timezone,
      }),
    }),
  locations: () =>
    allPages<Location>("/air-quality/locations", { country: "ALL" }),
  search: (q: string, country = "IN") =>
    request<Candidate[]>(`/locations/search?${query({ q, country })}`),
  resolve: (provider_id: number) =>
    request<Location>("/locations/resolve", {
      method: "POST",
      body: JSON.stringify({ provider_id }),
    }),
  current: (id: string, kind: Kind) =>
    request<Current>(
      `/air-quality/current?${query({ location_id: id, source_kind: kind })}`,
    ),
  history: (
    id: string,
    kind: Kind,
    pollutant: Pollutant,
    start: string,
    end: string,
  ) =>
    allPages<Measurement>("/air-quality/history", {
      location_id: id,
      source_kind: kind,
      pollutant,
      start,
      end,
    }),
  stations: (id: string) =>
    allPages<Station>("/air-quality/stations", { location_id: id }),
  external: (id: string, pollutant: Pollutant) =>
    request<ExternalForecast | null>(
      `/forecast/hourly?${query({ location_id: id, pollutant, horizon_hours: 72, kind: "external_forecast" })}`,
    ),
  prediction: (id: string, pollutant: Pollutant, horizon: number) =>
    request<Prediction | null>(
      `/forecast/model?${query({ location_id: id, pollutant, horizon_hours: horizon, experimental: true })}`,
    ),
  models: (target: Pollutant, horizon: number) =>
    allPages<Model>("/models", { target, horizon_hours: horizon }),
  metrics: (target: Pollutant, horizon: number, dataset?: string) =>
    allPages<Metric>("/models/metrics", {
      target,
      horizon_hours: horizon,
      split: "test",
      dataset_version_id: dataset,
    }),
  backtest: (version: string) =>
    request<Backtest>(
      `/models/${encodeURIComponent(version)}/predictions?limit=500`,
    ),
  sources: () => request<Provider[]>("/sources"),
  mapConfig: async () => {
    if (mapConfigCache && mapConfigCache.until > Date.now())
      return mapConfigCache.response;
    const response = await request<MapConfig>("/geography/map-config");
    mapConfigCache = { until: Date.now() + 60000, response };
    return response;
  },
  health: () =>
    request<{ status: string; database: string | null }>("/health/ready"),
  me: () => request<User>("/users/me"),
  preferences: () => request<Preferences>("/users/me/preferences"),
  savePreferences: (payload: PreferenceWrite) =>
    request<Preferences>("/users/me/preferences", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  saveProfile: (display_name: string | null) =>
    request<User>("/users/me", {
      method: "PATCH",
      body: JSON.stringify({ display_name }),
    }),
  alerts: () => allPages<Alert>("/alerts"),
  createAlert: (payload: AlertWrite) =>
    request<Alert>("/alerts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateAlert: (id: string, payload: AlertWrite) =>
    request<Alert>(`/alerts/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteAlert: (id: string) =>
    request<null>(`/alerts/${encodeURIComponent(id)}`, { method: "DELETE" }),
  alertHistory: (rule_id?: string) =>
    allPages<AlertEvent>("/alerts/history", { rule_id }),
  evaluateAlerts: () =>
    request<EvaluationBatch>("/alerts/evaluate", { method: "POST" }),
  refreshLocation: (id: string) =>
    request<RefreshBatch>(`/locations/${id}/refresh`, { method: "POST" }),
  refreshStatus: (id: string, ids: string[]) =>
    request<PublicJob[]>(
      `/locations/${id}/refresh-status?${ids.map((x) => `ids=${encodeURIComponent(x)}`).join("&")}`,
    ),
  system: () => request<SystemStatus>("/admin/system-status"),
  job: (id: string) => request<Job>(`/admin/jobs/${encodeURIComponent(id)}`),
  audit: () => allPages<Audit>("/admin/audit"),
  training: () => allPages<TrainingRun>("/admin/training-runs"),
  enqueueIngestion: (payload: IngestionWrite, key: string) =>
    request<Job>("/admin/ingestion-jobs", {
      method: "POST",
      headers: { "Idempotency-Key": key },
      body: JSON.stringify(payload),
    }),
  enqueueTraining: (payload: TrainingWrite, key: string) =>
    request<Job>("/admin/training-jobs", {
      method: "POST",
      headers: { "Idempotency-Key": key },
      body: JSON.stringify(payload),
    }),
  ingestion: () => allPages<Ingestion>("/admin/ingestion-status"),
  login: async (email: string, password: string) => {
    if (refreshInFlight) await refreshInFlight.catch(() => undefined);
    return request<{ access_token: string; expires_in: number }>(
      "/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      },
    );
  },
  refresh: refreshSession,
  logout: async () => {
    if (refreshInFlight) await refreshInFlight.catch(() => undefined);
    return request<null>("/auth/logout", { method: "POST" });
  },
};
