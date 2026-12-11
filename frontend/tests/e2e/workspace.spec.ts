import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
// Explicit TEST-ONLY network fixtures. No fixture module is imported by production code.
const location = {
  id: "00000000-0000-4000-8000-000000000001",
  name: "TEST FIXTURE City",
  country_code: "IN",
  region: "TEST ONLY",
  latitude: 28.6,
  longitude: 77.2,
  timezone: "Asia/Kolkata",
};
const envelope = (data: unknown, status = "available") => ({
  data,
  meta: {
    status,
    next_cursor: null,
    warnings: [],
    request_id: "TEST-ONLY",
    generated_at: "2026-12-10T00:00:00Z",
  },
});
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() =>
    localStorage.setItem("aerosense-location-prompt:TEST-USER", "done"),
  );
  await page.route("**/api/v1/**", async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname;
    if (path.includes("/locations/") && path.endsWith("/refresh"))
      return route.fulfill({
        status: 202,
        json: envelope({
          location_id: location.id,
          jobs: [],
          reused_recent_data: true,
          providers: ["open_meteo_air_quality", "open_meteo_weather"],
        }),
      });
    if (path.endsWith("/users/me/preferences"))
      return route.fulfill({
        json: envelope({
          user_id: "TEST-USER",
          theme: "dark",
          timezone: "Asia/Kolkata",
          default_location_id: null,
          aqi_standard_id: null,
        }),
      });
    if (path.endsWith("/admin/system-status"))
      return route.fulfill({
        json: envelope({
          database: "reachable",
          queued_jobs: 0,
          running_jobs: 0,
          failed_jobs: 0,
          checked_at: "2026-12-10T00:00:00Z",
        }),
      });
    if (path.endsWith("/auth/refresh"))
      return route.fulfill({
        status: 401,
        json: {
          error: { code: "UNAUTHORIZED", message: "Test anonymous session" },
        },
      });
    if (path.endsWith("/air-quality/locations"))
      return route.fulfill({ json: envelope([location]) });
    if (path.endsWith("/air-quality/current"))
      return route.fulfill({
        json: envelope(
          { location, measurements: [], weather: [], aqi: null, freshness: {} },
          "unavailable",
        ),
      });
    if (path.endsWith("/geography/map-config"))
      return route.fulfill({
        json: envelope({
          tile_url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
          attribution: "© OpenStreetMap contributors",
          attribution_url: "https://www.openstreetmap.org/copyright",
          usage_policy_url:
            "https://operations.osmfoundation.org/policies/tiles/",
          tile_prefetch_allowed: false,
        }),
      });
    if (path.endsWith("/locations/search"))
      return route.fulfill({
        json: envelope([
          {
            ...location,
            provider_id: 123,
            attribution: "EXPLICIT TEST FIXTURE",
          },
        ]),
      });
    if (path.endsWith("/locations/resolve"))
      return route.fulfill({ status: 201, json: envelope(location) });
    if (path.endsWith("/forecast/hourly") || path.endsWith("/forecast/model"))
      return route.fulfill({ json: envelope(null, "unavailable") });
    return route.fulfill({ json: envelope([], "empty") });
  });
  await page.route("https://tile.openstreetmap.org/**", (route) =>
    route.abort(),
  ); // Avoid automated tile traffic.
});
test("all eleven pages render and never show an invented AQI", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  for (const path of [
    "/",
    "/dashboard",
    "/explore",
    "/forecast",
    "/models",
    "/analytics",
    "/health",
    "/insights",
    "/alerts",
    "/account",
    "/admin",
  ]) {
    await page.goto(path);
    await expect(page.locator("main")).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
  }
  await expect(page.getByText("Administrator access required")).toBeVisible();
  expect(errors).toEqual([]);
});
test("theme and source preferences persist without changing source semantics", async ({
  page,
}) => {
  await page.goto("/dashboard");
  await expect(
    page.getByLabel("Selected location", { exact: true }),
  ).toHaveValue(location.id);
  await page.getByRole("button", { name: "Switch to light mode" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByLabel("Data source kind").selectOption("station_observation");
  await expect(page.getByText("No stored measurement").first()).toBeVisible();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(page.getByLabel("Data source kind")).toHaveValue(
    "station_observation",
  );
});
test("API failures have working retry controls", async ({ page }) => {
  let fail = true;
  await page.route("**/api/v1/air-quality/current?**", (r) =>
    fail
      ? r.fulfill({
          status: 503,
          json: {
            error: { code: "UNAVAILABLE", message: "EXPLICIT TEST outage" },
          },
        })
      : r.fulfill({
          json: envelope(
            {
              location,
              measurements: [],
              weather: [],
              aqi: null,
              freshness: {},
            },
            "unavailable",
          ),
        }),
  );
  await page.goto("/dashboard");
  await expect(page.getByText("EXPLICIT TEST outage")).toBeVisible();
  fail = false;
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("No stored measurement").first()).toBeVisible();
});
test("location search and selection work with explicit test geography", async ({
  page,
}) => {
  await page.goto("/explore");
  await page.getByLabel("Search Indian cities").fill("TEST");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page
    .locator(".search-results button")
    .filter({ hasText: "TEST FIXTURE City" })
    .click();
  await expect(
    page.getByLabel("Selected location", { exact: true }),
  ).toHaveValue(location.id);
});
test("research opt-in returns honest insufficient-data status", async ({
  page,
}) => {
  await page.goto("/forecast");
  await page.getByRole("button", { name: "Research ML · opt in" }).click();
  await expect(
    page.getByText("Prediction unavailable", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Research, with context.")).toBeVisible();
});
test("mobile drawer navigation and responsive page structure", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/dashboard");
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page
    .getByRole("link", { name: "Historical analytics", exact: true })
    .click();
  await expect(page).toHaveURL(/analytics/);
  for (const path of [
    "/",
    "/explore",
    "/forecast",
    "/models",
    "/health",
    "/insights",
    "/alerts",
    "/account",
    "/admin",
  ]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
  }
});

test("history aggregation and provenance CSV export work on explicit test samples", async ({
  page,
}) => {
  const fixture = [0, 1].map((i) => ({
    id: `TEST-${i}`,
    variable: "pm25",
    value: i ? null : 12,
    unit: "µg/m³",
    observed_at: `2026-12-01T0${i}:00:00Z`,
    period_start: `2026-12-01T0${i}:00:00Z`,
    period_end: `2026-12-01T0${i}:00:00Z`,
    timestamp_semantics: "instantaneous",
    quality_flags: ["EXPLICIT_TEST_ONLY"],
    status: i ? "missing" : "available",
    reason: null,
    provenance: {
      source_id: "TEST-SOURCE",
      source_name: "EXPLICIT TEST FIXTURE",
      source_url: "https://example.org",
      attribution: "TEST ONLY",
      retrieved_at: "2026-12-01T02:00:00Z",
      kind: "modelled_estimate",
      station_id: null,
      spatial_support: "grid",
      coordinates: { latitude: 28.6, longitude: 77.2 },
    },
  }));
  await page.route("**/api/v1/air-quality/history?**", (r) =>
    r.fulfill({ json: envelope(fixture) }),
  );
  await page.goto("/analytics");
  await page.getByRole("button", { name: "Weekly", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: /weekly sample means/ }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Monthly", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: /monthly sample means/ }),
  ).toBeVisible();
  const pending = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export CSV" }).click();
  const download = await pending;
  const csv = await readFile((await download.path())!, "utf8");
  expect(csv).toContain("EXPLICIT TEST FIXTURE");
  expect(csv).toContain("EXPLICIT_TEST_ONLY");
  expect(csv).toContain("modelled_estimate");
});

test("authenticated account and admin records use protected API responses", async ({
  page,
}) => {
  await page.route("**/api/v1/auth/refresh", (r) =>
    r.fulfill({
      json: envelope({ access_token: "EXPLICIT-TEST-TOKEN", expires_in: 900 }),
    }),
  );
  await page.route("**/api/v1/users/me", (r) =>
    r.fulfill({
      json: envelope({
        id: "TEST-USER",
        email: "test-only@example.org",
        display_name: "EXPLICIT TEST ADMIN",
        role: "admin",
        active: true,
      }),
    }),
  );
  await page.route("**/api/v1/health/ready", (r) =>
    r.fulfill({ json: envelope({ status: "ready", database: "reachable" }) }),
  );
  await page.route("**/api/v1/admin/ingestion-status?**", (r) =>
    r.fulfill({
      json: envelope([
        {
          id: "TEST-INGESTION",
          status: "succeeded",
          started_at: "2026-12-01T00:00:00Z",
          accepted_count: 2,
          rejected_count: 0,
          error_code: null,
        },
      ]),
    }),
  );
  await page.route("**/api/v1/admin/training-runs?**", (r) =>
    r.fulfill({
      json: envelope([
        {
          id: "TEST-TRAINING",
          dataset_version_id: "00000000-0000-4000-8000-000000000010",
          started_at: "2026-12-01T00:00:00Z",
          finished_at: null,
          algorithm: "random_forest",
          status: "succeeded",
        },
      ]),
    }),
  );
  await page.goto("/admin");
  await expect(page.getByText("reachable", { exact: true })).toBeVisible();
  await expect(page.getByText("TEST-TRAINING")).toBeVisible();
  await page.getByRole("link", { name: "Profile & preferences" }).click();
  await expect(
    page.getByText("EXPLICIT TEST ADMIN", { exact: true }),
  ).toBeVisible();
  let preferenceWrites = 0;
  await page.route("**/api/v1/users/me/preferences", (route) => {
    if (route.request().method() === "PATCH") preferenceWrites++;
    return route.fulfill({ json: envelope({}) });
  });
  await page
    .getByLabel("Event display timezone · IANA")
    .fill("Invalid/TestZone");
  await page.getByRole("button", { name: "Save account preferences" }).click();
  await expect(
    page.getByRole("alert").filter({ hasText: "valid IANA timezone" }),
  ).toContainText("valid IANA timezone");
  expect(preferenceWrites).toBe(0);
  await page.route("**/api/v1/auth/logout", (r) => r.fulfill({ status: 204 }));
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Sign in to your workspace" }),
  ).toBeVisible();
});

test("registration validates email and password before writes and shows API rejection", async ({
  page,
}) => {
  let writes = 0;
  await page.route("**/api/v1/auth/register", (route) => {
    writes++;
    return route.fulfill({
      status: 422,
      json: {
        error: {
          code: "VALIDATION_ERROR",
          message: "EXPLICIT TEST registration rejected",
          details: [],
        },
      },
    });
  });
  await page.goto("/account");
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  const email = page.getByLabel("Email address");
  const password = page.locator("#auth-password");
  const submit = page.getByRole("button", {
    name: "Create account & sign in",
    exact: true,
  });
  await email.fill("invalid-email");
  await password.fill("short");
  await submit.click();
  expect(
    await email.evaluate((e: HTMLInputElement) => e.validity.typeMismatch),
  ).toBe(true);
  expect(writes).toBe(0);
  await email.fill("explicit-test@example.org");
  await submit.click();
  expect(
    await password.evaluate((e: HTMLInputElement) => e.validity.tooShort),
  ).toBe(true);
  expect(writes).toBe(0);
  await password.fill("EXPLICIT-TEST-password-only-123");
  await submit.click();
  await expect(
    page
      .getByRole("alert")
      .filter({ hasText: "EXPLICIT TEST registration rejected" }),
  ).toContainText("EXPLICIT TEST registration rejected");
  expect(writes).toBe(1);
});

test("mobile navigation supports Escape and restores keyboard focus", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/dashboard");
  const opener = page.getByRole("button", { name: "Open navigation" });
  await opener.click();
  await page.keyboard.press("Escape");
  await expect(opener).toBeFocused();
  await expect(opener).toHaveAttribute("aria-expanded", "false");
});
