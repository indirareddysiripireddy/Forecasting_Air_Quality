import { chromium, expect } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

// Read-only smoke verification against the real local API. No fixture interception or database writes.
const base = "http://localhost:3000";
const output = resolve("../docs/verification");
await mkdir(output, { recursive: true });
const browser = await chromium.launch({ channel: "msedge", headless: true });
try {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const read = async (path) => {
    const response = await page.request.get(`${base}/api/v1${path}`);
    if (!response.ok())
      throw new Error(`Real API ${path}: ${response.status()}`);
    return response.json();
  };
  const health = await read("/health/ready");
  const locations = await read("/air-quality/locations?limit=200");
  if (!locations.data.length)
    throw new Error("No real stored location to verify.");
  const location = locations.data[0];
  const current = await read(
    `/air-quality/current?location_id=${location.id}&source_kind=modelled_estimate`,
  );
  const models = await read("/models?target=pm25&horizon_hours=24&limit=200");
  const metrics = await read(
    "/models/metrics?target=pm25&horizon_hours=24&split=test&limit=200",
  );
  await page.goto(`${base}/dashboard`);
  await expect(page.getByLabel("Selected location")).toHaveValue(location.id);
  await expect(page.getByText("Concentration, with context")).toBeVisible({
    timeout: 30000,
  });
  const first = current.data.measurements.find((row) => row.value !== null);
  if (first) {
    const formatted = new Intl.NumberFormat("en-IN", {
      maximumFractionDigits: 1,
    }).format(first.value);
    await expect(
      page.locator(".stat-value").filter({ hasText: formatted }).first(),
    ).toBeVisible({ timeout: 30000 });
  }
  await expect(page.locator(".chart svg").first()).toBeVisible({
    timeout: 30000,
  });
  await page.screenshot({
    path: resolve(output, "phase5_dashboard_dark.png"),
    fullPage: true,
  });
  await page.getByRole("button", { name: "Switch to light mode" }).click();
  await page.screenshot({
    path: resolve(output, "phase5_dashboard_light.png"),
    fullPage: true,
  });
  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await page.goto(`${base}/models`);
  await expect(
    page.getByRole("button", { name: "Random Forest", exact: true }),
  ).toBeVisible({ timeout: 30000 });
  await expect(page.locator(".chart svg").first()).toBeVisible({
    timeout: 30000,
  });
  await page.screenshot({
    path: resolve(output, "phase5_models.png"),
    fullPage: true,
  });
  await page.goto(base);
  await page.screenshot({
    path: resolve(output, "phase5_landing.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${base}/dashboard`);
  await expect(page.getByLabel("Selected location")).toHaveValue(location.id);
  await expect(page.getByText("Concentration, with context")).toBeVisible({
    timeout: 30000,
  });
  await page.screenshot({
    path: resolve(output, "phase5_dashboard_mobile.png"),
    fullPage: true,
  });
  if (errors.length) throw new Error(`Browser errors: ${errors.join("; ")}`);
  const summary = {
    verified_at: new Date().toISOString(),
    mode: "real_local_api_read_only",
    backend_ready: health.data.status,
    location: { id: location.id, name: location.name },
    current_status: current.meta.status,
    source_kind: "modelled_estimate",
    measurement_count: current.data.measurements.length,
    weather_count: current.data.weather.length,
    aqi: current.data.aqi,
    model_count_pm25_24h: models.data.length,
    test_metric_count_pm25_24h: metrics.data.length,
    browser_errors: errors,
    screenshots: [
      "phase5_dashboard_dark.png",
      "phase5_dashboard_light.png",
      "phase5_models.png",
      "phase5_landing.png",
      "phase5_dashboard_mobile.png",
    ],
  };
  await writeFile(
    resolve(output, "phase5_frontend_real.json"),
    JSON.stringify(summary, null, 2) + "\n",
  );
  console.log(JSON.stringify(summary, null, 2));
} finally {
  await browser.close();
}
