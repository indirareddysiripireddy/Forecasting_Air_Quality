import { beforeEach, afterEach, describe, it, expect, vi } from "vitest";
import { coordinates, deviceLocation } from "../src/lib/public-environment";

// Explicit isolated provider fixtures, never imported into the application.
const airFixture = {
  latitude: 28.6,
  longitude: 77.2,
  current: {
    time: "2026-12-10T16:00",
    pm2_5: 20,
    pm10: null,
    nitrogen_dioxide: 10,
    sulphur_dioxide: 4,
    carbon_monoxide: 1400,
    ozone: 12,
  },
  current_units: {
    pm2_5: "µg/m³",
    pm10: "µg/m³",
    nitrogen_dioxide: "µg/m³",
    sulphur_dioxide: "µg/m³",
    carbon_monoxide: "µg/m³",
    ozone: "µg/m³",
  },
};
const weatherFixture = {
  latitude: 28.6,
  longitude: 77.2,
  current: {
    time: "2026-12-10T16:00",
    temperature_2m: 22,
    relative_humidity_2m: 50,
    wind_speed_10m: 2,
  },
  current_units: {
    temperature_2m: "°C",
    relative_humidity_2m: "%",
    wind_speed_10m: "m/s",
  },
};
beforeEach(() => {
  vi.resetModules();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-10T16:01:00Z"));
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});
describe("device coordinate privacy and validation", () => {
  it("rounds before constructing a transient location and validates timezone", () => {
    const p = deviceLocation(28.613978, 77.20998, "Asia/Kolkata");
    expect(p.latitude).toBe(28.61);
    expect(p.longitude).toBe(77.21);
    expect(p.id).not.toContain("613978");
    expect(p.country_code).toBe("ZZ");
    expect(() => deviceLocation(28, 77, "Invalid/Zone")).toThrow();
  });
  it.each([
    [91, 0],
    [0, 181],
    [NaN, 1],
    [1, Infinity],
    ["28", 77],
  ])("rejects invalid coordinates %j", (lat, lon) => {
    expect(() => coordinates(lat, lon)).toThrow();
  });
});
describe("real-provider adapter", () => {
  it("preserves long provider cooldowns for the browser instead of retrying early", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response("rate limited", {
          status: 429,
          headers: { "Retry-After": "90" },
        }),
      ),
    );
    const { publicEnvironment } = await import("../src/lib/public-environment");
    await expect(
      publicEnvironment(
        "air-quality/current",
        "GET",
        new URLSearchParams({ location_id: "city:1261481" }),
      ),
    ).rejects.toMatchObject({ status: 429, retryAfter: 90 });
    expect(fetch).toHaveBeenCalledTimes(2); // One request per independent provider; no retry.
  });
  it("refresh performs genuine provider requests rather than only returning a success message", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: URL) =>
        Promise.resolve(
          new Response(
            JSON.stringify(
              url.host.startsWith("air-quality") ? airFixture : weatherFixture,
            ),
          ),
        ),
      ),
    );
    const { publicEnvironment } = await import("../src/lib/public-environment");
    const refreshed = await publicEnvironment(
      "locations/city:1261481/refresh",
      "POST",
      new URLSearchParams(),
    );
    expect(fetch).toHaveBeenCalledTimes(2);
    expect(refreshed.meta.warnings).toContain(
      "DIRECT_PROVIDER_RETRIEVAL_COMPLETED_NO_DATABASE_PERSISTENCE",
    );
  });
  it("normalizes actual response fields, keeps missing values and modelled attribution", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: URL) =>
        Promise.resolve(
          new Response(
            JSON.stringify(
              url.host.startsWith("air-quality") ? airFixture : weatherFixture,
            ),
          ),
        ),
      ),
    );
    const { publicEnvironment } = await import("../src/lib/public-environment");
    const result = await publicEnvironment(
      "air-quality/current",
      "GET",
      new URLSearchParams({ location_id: "city:1261481" }),
    );
    const data = result.data as {
      measurements: {
        variable: string;
        value: number | null;
        provenance: { kind: string };
      }[];
      aqi: null;
    };
    expect(data.measurements.find((m) => m.variable === "co")?.value).toBe(1.4);
    expect(
      data.measurements.find((m) => m.variable === "pm10")?.value,
    ).toBeNull();
    expect(data.measurements[0].provenance.kind).toBe("modelled_estimate");
    expect(data.aqi).toBeNull();
  });
  it("withholds unexpected units while retaining a healthy weather response", async () => {
    const bad = structuredClone(airFixture);
    bad.current_units.pm2_5 = "ppm";
    vi.stubGlobal(
      "fetch",
      vi.fn((url: URL) =>
        Promise.resolve(
          new Response(
            JSON.stringify(
              url.host.startsWith("air-quality") ? bad : weatherFixture,
            ),
          ),
        ),
      ),
    );
    const { publicEnvironment } = await import("../src/lib/public-environment");
    const r = await publicEnvironment(
      "air-quality/current",
      "GET",
      new URLSearchParams({ location_id: "city:1261481" }),
    );
    expect((r.data as { measurements: unknown[] }).measurements).toEqual([]);
    expect(r.meta.warnings).toContain("AIR_PROVIDER_INVALID_RESPONSE");
  });
  it("reports provider failure rather than inventing readings", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("denied", { status: 403 })),
    );
    const { publicEnvironment } = await import("../src/lib/public-environment");
    await expect(
      publicEnvironment(
        "air-quality/current",
        "GET",
        new URLSearchParams({ location_id: "city:1261481" }),
      ),
    ).rejects.toMatchObject({ code: "PROVIDER_UNAVAILABLE" });
  });
  it("caches original retrieval timestamps and never implies a connected account", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify(airFixture))),
    );
    const { provider, publicEnvironment } =
      await import("../src/lib/public-environment");
    const u = new URL("https://air-quality-api.open-meteo.com/v1/air-quality");
    const a = await provider(u);
    vi.setSystemTime(new Date("2026-12-10T16:02:00Z"));
    const b = await provider(u);
    expect(b.retrieved).toBe(a.retrieved);
    expect(fetch).toHaveBeenCalledTimes(1);
    await expect(
      publicEnvironment("auth/login", "POST", new URLSearchParams(), {
        email: "test-only@example.org",
      }),
    ).rejects.toMatchObject({ code: "BACKEND_NOT_CONFIGURED" });
  });
  it("publishes verified geography and genuine research without pretending live inference", async () => {
    const { publicEnvironment } = await import("../src/lib/public-environment");
    const cities = await publicEnvironment(
      "air-quality/locations",
      "GET",
      new URLSearchParams({ country: "ALL" }),
    );
    expect((cities.data as unknown[]).length).toBeGreaterThan(50);
    const research = await publicEnvironment(
      "models",
      "GET",
      new URLSearchParams({ target: "pm25", horizon_hours: "24" }),
    );
    const models = research.data as {
      version: string;
      production_eligible: boolean;
    }[];
    expect(models).toHaveLength(3);
    expect(models.every((m) => m.production_eligible === false)).toBe(true);
    expect(research.meta.warnings).toContain(
      "PUBLISHED_HISTORICAL_RESEARCH_SNAPSHOT",
    );
    const report = await publicEnvironment(
      `models/${models[0].version}/predictions`,
      "GET",
      new URLSearchParams(),
    );
    expect(
      (report.data as { points: unknown[] }).points.length,
    ).toBeGreaterThan(0);
    const metrics = await publicEnvironment(
      "models/metrics",
      "GET",
      new URLSearchParams({ target: "pm10", horizon_hours: "24" }),
    );
    expect((metrics.data as unknown[]).length).toBe(12);
    await expect(
      publicEnvironment(
        "models/unknown/predictions",
        "GET",
        new URLSearchParams(),
      ),
    ).rejects.toMatchObject({ code: "RESEARCH_REPORT_NOT_FOUND" });
    expect(
      (await publicEnvironment("forecast/model", "GET", new URLSearchParams()))
        .data,
    ).toBeNull();
  });
});
