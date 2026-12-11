import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { writeFile, mkdir } from "node:fs/promises";
import { resolve } from "node:path";

const verificationPhase =
  process.env.AEROSENSE_VERIFICATION_PHASE === "phase8" ? "phase8" : "phase7";
const location = {
  id: "00000000-0000-4000-8000-000000000001",
  name: "EXPLICIT TEST CITY",
  country_code: "IN",
  region: "TEST ONLY",
  latitude: 28.6,
  longitude: 77.2,
  timezone: "Asia/Kolkata",
  geocoder_ref: null,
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
  await page.route("**/api/v1/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/auth/refresh"))
      return route.fulfill({
        status: 401,
        json: {
          error: { code: "UNAUTHORIZED", message: "EXPLICIT anonymous test" },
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
    if (path.endsWith("/refresh"))
      return route.fulfill({
        status: 202,
        json: envelope({
          location_id: location.id,
          jobs: [],
          reused_recent_data: true,
          providers: [],
        }),
      });
    if (path.endsWith("/geography/map-config"))
      return route.fulfill({
        json: envelope({
          tile_url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
          attribution: "© OpenStreetMap contributors",
          attribution_url: "https://www.openstreetmap.org/copyright",
          usage_policy_url:
            "https://operations.osmfoundation.org/policies/tiles/",
          geocoding_provider: "TEST ONLY",
          tile_prefetch_allowed: false,
        }),
      });
    if (path.endsWith("/air-quality/stations"))
      return route.fulfill({
        json: envelope([
          {
            id: "TEST-STATION",
            name: '<img src=x onerror="window.__unsafe=true"> TEST ONLY',
            source_id: "TEST-SOURCE",
            external_id: "TEST-ONLY",
            location_id: location.id,
            operator: "TEST ONLY",
            latitude: 28.68,
            longitude: 77.28,
            active: true,
          },
        ]),
      });
    if (path.endsWith("/forecast/hourly") || path.endsWith("/forecast/model"))
      return route.fulfill({ json: envelope(null, "unavailable") });
    return route.fulfill({ json: envelope([], "empty") });
  });
  await page.route("https://tile.openstreetmap.org/**", (route) =>
    route.abort(),
  );
});
const pages = [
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
];

test("blocked browser storage does not break dashboard initialization", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "localStorage", {
      get() {
        throw new DOMException("TEST ONLY storage denied", "SecurityError");
      },
    });
  });
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/dashboard");
  await expect(
    page.getByLabel("Selected location", { exact: true }),
  ).toHaveValue(location.id);
  await expect(
    page.getByRole("button", { name: /Switch to light mode/i }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});
for (const theme of ["dark", "light"] as const) {
  test(`WCAG automated checks across eleven pages · ${theme}`, async ({
    page,
  }) => {
    test.setTimeout(180000);
    await page.addInitScript(
      (theme) => localStorage.setItem("aerosense-theme", theme),
      theme,
    );
    const report = [];
    for (const path of pages) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      if (path === "/explore")
        await expect(page.locator(".leaflet-container")).toBeVisible();
      const result = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
        .analyze();
      report.push({
        path,
        violations: result.violations.map((v) => ({
          id: v.id,
          impact: v.impact,
          description: v.description,
          nodes: v.nodes.map((n) => ({
            target: n.target,
            failureSummary: n.failureSummary,
          })),
        })),
      });
    }
    const out = resolve("../docs/verification");
    await mkdir(out, { recursive: true });
    await writeFile(
      resolve(out, `${verificationPhase}_accessibility_${theme}.json`),
      JSON.stringify(report, null, 2) + "\n",
    );
    expect(report.flatMap((r) => r.violations)).toEqual([]);
  });
}
test("verified map markers have escaped popups and offline tiles remain honest", async ({
  page,
}) => {
  await page.goto("/explore");
  const marker = page.locator(".leaflet-overlay-pane path").first();
  await expect(marker).toBeVisible();
  await marker.focus();
  await marker.press("Enter");
  await expect(page.locator(".leaflet-popup-content")).toContainText(
    "<img src=x",
  );
  expect(await page.evaluate(() => "__unsafe" in window)).toBeFalsy();
  await expect(
    page.getByText("Some map tiles could not load. Check connectivity."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Recenter" }).click();
  await expect(
    page.getByText("Some map tiles could not load. Check connectivity."),
  ).toBeVisible();
});
test("all pages fit small phone, tablet and desktop layouts", async ({
  page,
}) => {
  test.setTimeout(180000);
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const path of pages) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBeTruthy();
    }
  }
});
