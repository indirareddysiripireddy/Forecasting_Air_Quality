/** Real, stateless public-provider access for Vercel and temporary device coordinates.
 * Does not implement accounts, persistence, station observations or trained ML.
 */
import cities from "./city-catalog.json";
import type { Location, Measurement, Candidate } from "./types";

export class PublicAPIError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public retryAfter?: number,
  ) {
    super(message);
  }
}
type JSONRecord = Record<string, unknown>;
const cache = new Map<
  string,
  { expires: number; body: JSONRecord; retrieved: string }
>();
export async function provider(url: URL, ttl = 120) {
  const key = url.toString(),
    saved = cache.get(key);
  if (saved && saved.expires > Date.now()) return saved;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const response = await fetch(url, {
        cache: "no-store",
        signal: AbortSignal.timeout(12000),
      });
      if (!response.ok) {
        const rawDelay = response.headers.get("retry-after") ?? "0";
        const numericDelay = Number(rawDelay);
        const delay = Number.isFinite(numericDelay)
          ? Math.max(0, numericDelay)
          : Math.max(0, (Date.parse(rawDelay) - Date.now()) / 1000);
        if (
          attempt === 0 &&
          [429, 502, 503, 504].includes(response.status) &&
          delay <= 1
        ) {
          await new Promise((r) => setTimeout(r, Math.max(350, delay * 1000)));
          continue;
        }
        throw new PublicAPIError(
          response.status === 429 ? 429 : 502,
          "PROVIDER_UNAVAILABLE",
          "The environmental provider is unavailable. Please try again later.",
          response.status === 429 || delay > 1
            ? Math.max(3, Math.ceil(delay || 60))
            : undefined,
        );
      }
      const body = await response.json();
      if (!body || typeof body !== "object" || body.error)
        throw new PublicAPIError(
          502,
          "INVALID_PROVIDER_RESPONSE",
          "The provider returned an invalid response.",
        );
      const result = {
        body: body as JSONRecord,
        retrieved: new Date().toISOString(),
        expires: Date.now() + ttl * 1000,
      };
      if (cache.size >= 150) cache.delete(cache.keys().next().value!);
      cache.set(key, result);
      return result;
    } catch (e) {
      if (e instanceof PublicAPIError) throw e;
      if (attempt === 1)
        throw new PublicAPIError(
          502,
          "PROVIDER_UNAVAILABLE",
          "Unable to reach the environmental provider. No replacement values are supplied.",
        );
      await new Promise((r) => setTimeout(r, 350));
    }
  }
  throw new PublicAPIError(502, "PROVIDER_UNAVAILABLE", "Provider unavailable");
}
export function envelope(
  data: unknown,
  status = "available",
  warnings: string[] = [],
) {
  return {
    data,
    meta: {
      status,
      warnings,
      next_cursor: null,
      request_id: crypto.randomUUID(),
      generated_at: new Date().toISOString(),
    },
  };
}
function url(base: string, params: Record<string, string | number>) {
  const u = new URL(base);
  for (const [k, v] of Object.entries(params)) u.searchParams.set(k, String(v));
  return u;
}
export function coordinates(latitude: unknown, longitude: unknown) {
  if (
    typeof latitude !== "number" ||
    !Number.isFinite(latitude) ||
    Math.abs(latitude) > 90 ||
    typeof longitude !== "number" ||
    !Number.isFinite(longitude) ||
    Math.abs(longitude) > 180
  )
    throw new PublicAPIError(
      422,
      "INVALID_COORDINATES",
      "Valid latitude and longitude are required.",
    );
  return {
    latitude: Math.round(latitude * 100) / 100,
    longitude: Math.round(longitude * 100) / 100,
  };
}
export function deviceLocation(
  latitude: unknown,
  longitude: unknown,
  timezone: unknown,
): Location {
  const point = coordinates(latitude, longitude);
  const zone = typeof timezone === "string" ? timezone : "UTC";
  try {
    new Intl.DateTimeFormat("en", { timeZone: zone }).format();
  } catch {
    throw new PublicAPIError(
      422,
      "INVALID_TIMEZONE",
      "A valid timezone is required.",
    );
  }
  return {
    id: `point:${point.latitude}:${point.longitude}:${encodeURIComponent(zone)}`,
    name: "Current location",
    country_code: "ZZ",
    region: "Device coordinates · rounded to about 1 km",
    ...point,
    timezone: zone,
    geocoder_ref: null,
  };
}
function candidate(row: JSONRecord): Candidate {
  if (
    !Number.isInteger(row.id) ||
    typeof row.name !== "string" ||
    typeof row.country_code !== "string" ||
    typeof row.timezone !== "string"
  )
    throw new PublicAPIError(
      502,
      "INVALID_GEOCODER_RESPONSE",
      "Location metadata is incomplete.",
    );
  coordinates(row.latitude, row.longitude);
  return {
    provider_id: row.id as number,
    name: row.name,
    country_code: row.country_code,
    latitude: row.latitude as number,
    longitude: row.longitude as number,
    region: typeof row.admin1 === "string" ? row.admin1 : null,
    timezone: row.timezone,
    geocoder_ref: `open_meteo:${row.id}`,
    attribution: "Open-Meteo Geocoding / GeoNames",
  };
}
async function resolve(id: number): Promise<Location> {
  const known = cities.find((c) => c.provider_id === id);
  if (known) return known;
  const { body } = await provider(
    url("https://geocoding-api.open-meteo.com/v1/get", { id }),
    86400,
  );
  const c = candidate(body);
  return {
    id: `city:${c.provider_id}`,
    name: c.name,
    country_code: c.country_code,
    latitude: c.latitude,
    longitude: c.longitude,
    region: c.region,
    timezone: c.timezone,
    geocoder_ref: c.geocoder_ref,
  };
}
async function location(id: string | null) {
  if (id?.startsWith("point:")) {
    const [, lat, lon, ...zone] = id.split(":");
    return deviceLocation(
      Number(lat),
      Number(lon),
      decodeURIComponent(zone.join(":")),
    );
  }
  const match = /^city:(\d{1,12})$/.exec(id ?? "");
  if (!match)
    throw new PublicAPIError(
      422,
      "INVALID_LOCATION",
      "Choose a city or use your current location.",
    );
  return resolve(Number(match[1]));
}
const air: Record<string, string> = {
  pm25: "pm2_5",
  pm10: "pm10",
  no2: "nitrogen_dioxide",
  so2: "sulphur_dioxide",
  co: "carbon_monoxide",
  o3: "ozone",
};
const weather: Record<string, string> = {
  temperature: "temperature_2m",
  humidity: "relative_humidity_2m",
  wind_speed: "wind_speed_10m",
};
function variable(code: string) {
  if (!air[code] && !weather[code])
    throw new PublicAPIError(
      422,
      "INVALID_VARIABLE",
      "Choose a supported pollutant or weather variable.",
    );
  return air[code] ?? weather[code];
}
function unit(code: string) {
  return code === "co"
    ? "mg/m³"
    : code === "temperature"
      ? "°C"
      : code === "humidity"
        ? "%"
        : code === "wind_speed"
          ? "m/s"
          : "µg/m³";
}
function validateUnits(
  body: JSONRecord,
  section: "current" | "hourly",
  codes: string[],
) {
  const units = body[`${section}_units`] as Record<string, unknown>;
  for (const code of codes) {
    const raw = units?.[variable(code)],
      expected = code === "co" ? "µg/m³" : unit(code);
    if (typeof raw !== "string" || raw.replaceAll("μ", "µ") !== expected)
      throw new PublicAPIError(
        502,
        "INVALID_PROVIDER_UNITS",
        "The provider returned unsupported units. Values are withheld.",
      );
  }
}
function value(raw: unknown, code: string) {
  return typeof raw === "number" &&
    Number.isFinite(raw) &&
    (code === "temperature" || raw >= 0) &&
    (code !== "humidity" || raw <= 100)
    ? code === "co"
      ? raw / 1000
      : raw
    : null;
}
function timestamp(raw: unknown) {
  if (typeof raw !== "string")
    throw new PublicAPIError(
      502,
      "INVALID_PROVIDER_RESPONSE",
      "Missing observation timestamp.",
    );
  const t = raw.endsWith("Z") ? raw : `${raw}Z`;
  if (!Number.isFinite(Date.parse(t)))
    throw new PublicAPIError(
      502,
      "INVALID_PROVIDER_RESPONSE",
      "Invalid observation timestamp.",
    );
  return new Date(t).toISOString();
}
async function environmental(
  l: Location,
  domain: "air" | "weather",
  params: Record<string, string | number>,
) {
  const base =
    domain === "air"
      ? "https://air-quality-api.open-meteo.com/v1/air-quality"
      : "https://api.open-meteo.com/v1/forecast";
  return provider(
    url(base, {
      latitude: l.latitude,
      longitude: l.longitude,
      timezone: "UTC",
      ...(domain === "weather" ? { wind_speed_unit: "ms" } : {}),
      ...params,
    }),
  );
}
function measurement(
  l: Location,
  code: string,
  raw: unknown,
  at: string,
  retrieved: string,
  grid: JSONRecord,
): Measurement {
  const v = value(raw, code),
    isAir = !!air[code];
  return {
    id: `${l.id}:${code}:${at}`,
    variable: code,
    value: v,
    unit: unit(code),
    raw_unit: code === "co" ? "µg/m³" : unit(code),
    period_start: at,
    period_end: at,
    observed_at: at,
    timestamp_semantics: isAir ? "instantaneous" : "provider_sample",
    revision: 1,
    quality_flags: [
      "model_output",
      ...(isAir ? ["provider_hourly_sample_not_aqi_average"] : []),
    ],
    status:
      v === null
        ? "missing"
        : Date.now() - Date.parse(at) > 3 * 3600000
          ? "stale"
          : "available",
    reason: v === null ? "MISSING_OR_INVALID_PROVIDER_VALUE" : null,
    provenance: {
      source_id: isAir ? "open_meteo_air_quality" : "open_meteo_weather",
      source_name: isAir
        ? "Open-Meteo / CAMS global air quality"
        : "Open-Meteo weather models",
      source_url: isAir
        ? "https://open-meteo.com/en/docs/air-quality-api"
        : "https://open-meteo.com/en/docs",
      attribution: isAir
        ? "Open-Meteo; CAMS atmospheric composition forecasts (Copernicus Atmosphere Monitoring Service)"
        : "Weather data by Open-Meteo and its documented upstream weather models",
      license_url: "https://open-meteo.com/en/terms",
      kind: "modelled_estimate",
      station_id: null,
      spatial_support: "grid",
      coordinates: { latitude: l.latitude, longitude: l.longitude },
      grid_metadata: {
        latitude: grid.latitude,
        longitude: grid.longitude,
        delivery:
          "Direct provider response; not persisted in the project database",
      },
      issued_at: null,
      retrieved_at: retrieved,
      model_version: null,
    },
  };
}
export async function publicEnvironment(
  path: string,
  method: string,
  params: URLSearchParams,
  body: JSONRecord = {},
) {
  if (path === "locations/current" && method === "POST")
    return envelope(
      deviceLocation(body.latitude, body.longitude, body.timezone),
    );
  if (path === "air-quality/locations" && method === "GET")
    return envelope(
      cities.filter(
        (c) =>
          (!params.get("country") ||
            params.get("country") === "ALL" ||
            c.country_code === params.get("country")) &&
          (!params.get("q") ||
            c.name.toLowerCase().includes(params.get("q")!.toLowerCase())),
      ),
    );
  if (path === "locations/search" && method === "GET") {
    const q = params.get("q")?.trim() ?? "",
      country = params.get("country") ?? "IN";
    if (q.length < 2 || q.length > 100 || !/^([A-Z]{2}|ALL)$/.test(country))
      throw new PublicAPIError(
        422,
        "INVALID_SEARCH",
        "Enter at least two characters and a valid country filter.",
      );
    const { body } = await provider(
      url("https://geocoding-api.open-meteo.com/v1/search", {
        name: q,
        count: 20,
        language: "en",
        format: "json",
        ...(country !== "ALL" ? { countryCode: country } : {}),
      }),
      86400,
    );
    if (body.results !== undefined && !Array.isArray(body.results))
      throw new PublicAPIError(
        502,
        "INVALID_GEOCODER_RESPONSE",
        "Invalid city search response.",
      );
    const data = ((body.results ?? []) as JSONRecord[]).map(candidate);
    return envelope(data, data.length ? "available" : "empty");
  }
  if (path === "locations/resolve" && method === "POST") {
    if (
      !Number.isInteger(body.provider_id) ||
      (body.provider_id as number) <= 0
    )
      throw new PublicAPIError(
        422,
        "INVALID_LOCATION",
        "Choose a verified city result.",
      );
    return envelope(await resolve(body.provider_id as number));
  }
  if (path === "geography/map-config")
    return envelope({
      tile_url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
      attribution: "© OpenStreetMap contributors",
      attribution_url: "https://www.openstreetmap.org/copyright",
      usage_policy_url: "https://operations.osmfoundation.org/policies/tiles/",
      geocoding_provider: "Open-Meteo / GeoNames",
      tile_prefetch_allowed: false,
    });
  if (path === "health" || path === "health/ready")
    return envelope(
      { status: "public_provider_mode", database: "Not connected" },
      "partial",
      ["HOSTED_BACKEND_NOT_CONFIGURED"],
    );
  if (
    path.startsWith("auth/") ||
    path.startsWith("users/") ||
    path.startsWith("admin/") ||
    path.startsWith("alerts")
  )
    throw new PublicAPIError(
      503,
      "BACKEND_NOT_CONFIGURED",
      "Account, saved preferences, alerts and admin services require the hosted FastAPI backend. Public environmental data is available without signing in.",
    );
  if (path === "sources")
    return envelope(
      ["air_quality", "weather"].map((x) => ({
        code: `open_meteo_${x}`,
        name:
          x === "air_quality"
            ? "Open-Meteo / CAMS air quality"
            : "Open-Meteo weather models",
        source_url: "https://open-meteo.com/",
        license_url: "https://open-meteo.com/en/terms",
        attribution: "Open-Meteo and its documented upstream providers",
        configured: true,
        capabilities: ["modelled_estimate", "external_forecast"],
        status: "not_verified",
        latest_ingestion_at: null,
        error_code: null,
      })),
      "partial",
      ["DIRECT_PROVIDER_MODE_NO_DATABASE_PERSISTENCE"],
    );
  if (
    path === "models" ||
    path === "models/metrics" ||
    /^models\/.+\/(predictions|explanations)$/.test(path)
  ) {
    const snapshot = (await import("./research-snapshot.json")).default;
    const warnings = [
      "PUBLISHED_HISTORICAL_RESEARCH_SNAPSHOT",
      "NOT_LIVE_INFERENCE_OR_STATION_VALIDATION",
    ];
    if (path === "models" || path === "models/metrics") {
      const rows = path === "models" ? snapshot.models : snapshot.metrics;
      return envelope(
        rows.filter(
          (r) =>
            (!params.get("target") || r.target === params.get("target")) &&
            (!params.get("horizon_hours") ||
              r.horizon_hours === Number(params.get("horizon_hours"))) &&
            (!params.get("dataset_version_id") ||
              r.dataset_version_id === params.get("dataset_version_id")),
        ),
        "available",
        warnings,
      );
    }
    const [, version, operation] = path.split("/");
    const records: Record<string, unknown> =
      operation === "predictions" ? snapshot.backtests : snapshot.explanations;
    if (records[version])
      return envelope(records[version], "available", warnings);
    throw new PublicAPIError(
      404,
      "RESEARCH_REPORT_NOT_FOUND",
      "This experiment is not included in the published research report.",
    );
  }
  if (path === "forecast/model")
    return envelope(null, "unavailable", ["NO_ELIGIBLE_OPERATIONAL_MODEL"]);
  if (path === "air-quality/stations")
    return envelope([], "empty", ["NO_VERIFIED_STATION_FEED_CONNECTED"]);
  if (/^locations\/.+\/refresh$/.test(path) && method === "POST") {
    const id = path.slice("locations/".length, -"/refresh".length);
    const target = await location(id);
    for (const key of cache.keys()) {
      const cachedURL = new URL(key);
      if (
        cachedURL.searchParams.get("latitude") === String(target.latitude) &&
        cachedURL.searchParams.get("longitude") === String(target.longitude)
      )
        cache.delete(key);
    }
    await Promise.all([
      environmental(target, "air", { current: Object.values(air).join(",") }),
      environmental(target, "weather", {
        current: Object.values(weather).join(","),
      }),
    ]);
    return envelope(
      {
        location_id: id,
        jobs: [],
        reused_recent_data: false,
        providers: ["open_meteo_air_quality", "open_meteo_weather"],
      },
      "available",
      ["DIRECT_PROVIDER_RETRIEVAL_COMPLETED_NO_DATABASE_PERSISTENCE"],
    );
  }
  if (method !== "GET")
    throw new PublicAPIError(
      503,
      "BACKEND_NOT_CONFIGURED",
      "This operation requires the hosted FastAPI backend.",
    );
  const l = await location(params.get("location_id"));
  if (path === "air-quality/current") {
    if (params.get("source_kind") === "station_observation")
      return envelope(
        {
          location: l,
          measurements: [],
          weather: [],
          aqi: null,
          freshness: {},
        },
        "unavailable",
        ["NO_VERIFIED_STATION_FEED_CONNECTED"],
      );
    const results = await Promise.allSettled([
      environmental(l, "air", { current: Object.values(air).join(",") }),
      environmental(l, "weather", {
        current: Object.values(weather).join(","),
      }),
    ]);
    const readings: Measurement[][] = [[], []];
    const failures: string[] = [];
    for (let i = 0; i < results.length; i++) {
      const result = results[i];
      if (result.status === "rejected") {
        failures.push(
          i === 0 ? "AIR_PROVIDER_UNAVAILABLE" : "WEATHER_PROVIDER_UNAVAILABLE",
        );
        continue;
      }
      try {
        const { body, retrieved } = result.value;
        validateUnits(body, "current", Object.keys(i === 0 ? air : weather));
        const current = body.current as JSONRecord;
        if (!current || typeof current !== "object")
          throw new PublicAPIError(
            502,
            "INVALID_PROVIDER_RESPONSE",
            "Missing current conditions.",
          );
        const at = timestamp(current.time);
        for (const code of Object.keys(i === 0 ? air : weather))
          readings[i].push(
            measurement(l, code, current[variable(code)], at, retrieved, body),
          );
      } catch {
        readings[i] = [];
        failures.push(
          i === 0
            ? "AIR_PROVIDER_INVALID_RESPONSE"
            : "WEATHER_PROVIDER_INVALID_RESPONSE",
        );
      }
    }
    if (failures.length === 2) {
      const rateLimited = results
        .filter(
          (r) =>
            r.status === "rejected" &&
            r.reason instanceof PublicAPIError &&
            r.reason.retryAfter,
        )
        .map((r) =>
          r.status === "rejected" ? (r.reason as PublicAPIError) : null,
        )
        .filter((e): e is PublicAPIError => e !== null)
        .sort((a, b) => (b.retryAfter ?? 0) - (a.retryAfter ?? 0))[0];
      if (rateLimited) throw rateLimited;
      throw new PublicAPIError(
        502,
        "PROVIDER_UNAVAILABLE",
        "Both environmental providers are unavailable. No replacement values are supplied.",
      );
    }
    return envelope(
      {
        location: l,
        measurements: readings[0],
        weather: readings[1],
        aqi: null,
        freshness: {},
      },
      "partial",
      [
        "AQI_REQUIRES_VERIFIED_AVERAGING_WINDOWS",
        "DIRECT_PROVIDER_MODE_NO_DATABASE_PERSISTENCE",
        ...failures,
      ],
    );
  }
  if (
    path === "air-quality/history" ||
    path === "weather/history" ||
    path === "forecast/hourly"
  ) {
    if (params.get("source_kind") === "station_observation")
      return envelope([], "empty");
    const code = params.get("pollutant") ?? params.get("variable") ?? "pm25",
      v = variable(code),
      future = path === "forecast/hourly";
    const start = new Date(params.get("start") ?? Date.now() - 7 * 86400000),
      end = new Date(params.get("end") ?? Date.now());
    if (
      !future &&
      (!Number.isFinite(+start) ||
        !Number.isFinite(+end) ||
        start >= end ||
        +end - +start > 31 * 86400000 ||
        Date.now() - +start > 91 * 86400000)
    )
      throw new PublicAPIError(
        422,
        "HISTORY_RANGE_UNSUPPORTED",
        "Direct provider history supports up to 31 days per request within the most recent 91 days. Narrow the date range.",
      );
    const fetched = await environmental(l, air[code] ? "air" : "weather", {
      hourly: v,
      ...(future
        ? { forecast_days: 4 }
        : {
            start_date: start.toISOString().slice(0, 10),
            end_date: end.toISOString().slice(0, 10),
          }),
    });
    validateUnits(fetched.body, "hourly", [code]);
    const hourly = fetched.body.hourly as Record<string, unknown[]>;
    if (
      !hourly ||
      !Array.isArray(hourly.time) ||
      !Array.isArray(hourly[v]) ||
      hourly.time.length !== hourly[v].length
    )
      throw new PublicAPIError(
        502,
        "INVALID_PROVIDER_RESPONSE",
        "The provider returned an invalid hourly time series.",
      );
    const now = Date.now(),
      horizon = Number(params.get("horizon_hours") ?? 72);
    if (!Number.isFinite(horizon) || horizon < 1 || horizon > 72)
      throw new PublicAPIError(
        422,
        "INVALID_HORIZON",
        "Choose a horizon between 1 and 72 hours.",
      );
    const points = hourly.time
      .map((t, i) => ({ at: timestamp(t), raw: hourly[v][i] }))
      .filter((p) =>
        future
          ? Date.parse(p.at) > now &&
            Date.parse(p.at) <= now + horizon * 3600000
          : Date.parse(p.at) >= +start &&
            Date.parse(p.at) < +end &&
            Date.parse(p.at) <= now,
      );
    if (!future)
      return envelope(
        points.map((p) =>
          measurement(l, code, p.raw, p.at, fetched.retrieved, fetched.body),
        ),
        points.length ? "available" : "empty",
        ["DIRECT_PROVIDER_MODE_NO_DATABASE_PERSISTENCE"],
      );
    return envelope(
      {
        id: `external:${l.id}:${fetched.retrieved}`,
        location_id: l.id,
        kind: "external_forecast",
        issued_at: null,
        retrieved_at: fetched.retrieved,
        available_at: fetched.retrieved,
        source_name: air[code]
          ? "Open-Meteo / CAMS atmospheric forecast"
          : "Open-Meteo weather forecast",
        attribution:
          "Open-Meteo and its documented upstream atmospheric models",
        source_url: "https://open-meteo.com/",
        source_metadata: {
          latitude: fetched.body.latitude,
          longitude: fetched.body.longitude,
        },
        aqi: null,
        points: points.map((p) => ({
          valid_at: p.at,
          horizon_hours: (Date.parse(p.at) - now) / 3600000,
          variable: code,
          value: value(p.raw, code),
          unit: unit(code),
          quality_flags: ["external_atmospheric_forecast"],
        })),
      },
      points.length ? "available" : "unavailable",
      [
        "THIRD_PARTY_FORECAST_NOT_LOCAL_ML",
        "AQI_REQUIRES_VERIFIED_AVERAGING_WINDOWS",
      ],
    );
  }
  throw new PublicAPIError(
    404,
    "NOT_FOUND",
    "This API operation is not available.",
  );
}
