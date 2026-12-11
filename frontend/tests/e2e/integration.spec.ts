import { test, expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { randomUUID } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

// REAL API journeys. No environmental fixtures, intercepted API payloads or production users.
test.skip(
  process.env.AEROSENSE_REAL_E2E !== "1",
  "Requires the guarded isolated real-data workflow stack",
);
const email = `phase6-${randomUUID()}@example.org`;
const password = `${randomUUID()}-Safe!31`;
let locationId = "";
let registeredUserId = "";
const verificationPhase =
  process.env.AEROSENSE_VERIFICATION_PHASE === "phase8" ? "phase8" : "phase7";
async function auditPopulatedChart(page: Page, name: string) {
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  await writeFile(
    resolve(
      `../docs/verification/${verificationPhase}_real_${name}_accessibility.json`,
    ),
    JSON.stringify(result.violations, null, 2) + "\n",
  );
  expect(result.violations).toEqual([]);
}
test.beforeAll(async ({ request }) => {
  expect(process.env.TEST_DATABASE_URL).toBeTruthy();
  const response = await request.post("/api/v1/auth/register", {
    data: { email, password, display_name: "Phase 6 workflow identity" },
  });
  expect(response.status()).toBe(201);
  registeredUserId = (await response.json()).data.id;
  const locations = await request.get("/api/v1/air-quality/locations");
  const body = await locations.json();
  locationId = body.data.find(
    (l: { name: string }) => l.name === "New Delhi",
  ).id;
});
test.beforeEach(async ({ page, context }, testInfo) => {
  await page.addInitScript(
    (id) => localStorage.setItem(`aerosense-location-prompt:${id}`, "done"),
    registeredUserId,
  );
  if (/Workflow 5|Account workflow|Admin workflow/.test(testInfo.title)) {
    const response = await context.request.post("/api/v1/auth/login", {
      data: { email, password },
    });
    expect(response.ok()).toBeTruthy();
  }
  await page.route("https://tile.openstreetmap.org/**", (route) =>
    route.abort(),
  );
});
test("Workflow 1: dashboard city selection displays real air quality and weather", async ({
  page,
  request,
}) => {
  const current = await (
    await request.get(
      `/api/v1/air-quality/current?location_id=${locationId}&source_kind=modelled_estimate`,
    )
  ).json();
  expect(current.data.measurements.length).toBeGreaterThanOrEqual(6);
  await page.goto("/dashboard");
  await page
    .getByLabel("Selected location", { exact: true })
    .selectOption(locationId);
  await page.getByLabel("Data source kind").selectOption("modelled_estimate");
  const reading = current.data.measurements.find(
    (r: { variable: string }) => r.variable === "pm25",
  );
  const formatted = new Intl.NumberFormat("en-IN", {
    maximumFractionDigits: 1,
  }).format(reading.value);
  await expect(
    page
      .locator(".stat-card")
      .filter({ hasText: "PM2.5" })
      .locator(".stat-value"),
  ).toContainText(formatted, { timeout: 30000 });
  await expect(page.getByText("Concentration, with context")).toBeVisible();
  await expect(
    page.getByText("Relative humidity", { exact: true }),
  ).toBeVisible();
  expect(current.data.aqi).toBeNull();
  await page.screenshot({
    path: resolve(`../docs/verification/${verificationPhase}_dashboard.png`),
    fullPage: true,
  });
});
test("Workflow 2: pollutant selection displays real external and research future points", async ({
  page,
}) => {
  test.setTimeout(150000);
  await page.goto("/forecast");
  // Refresh real inputs explicitly; a retained clone may have aged since setup.
  await page
    .getByRole("button", {
      name: "Retrieve latest estimates & external forecast",
    })
    .click();
  await expect(
    page.getByRole("button", {
      name: "Retrieve latest estimates & external forecast",
    }),
  ).toBeEnabled({ timeout: 100000 });
  await page.getByLabel("Pollutant", { exact: true }).selectOption("pm10");
  await expect(page.locator(".chart svg").first()).toBeVisible({
    timeout: 30000,
  });
  await page.getByRole("button", { name: "Research ML · opt in" }).click();
  await expect(page.locator(".stat-value.green")).toBeVisible({
    timeout: 30000,
  });
  await expect(page.getByText("Research, with context.")).toBeVisible();
  await auditPopulatedChart(page, "forecast");
});
test("Workflow 3: compare actual trained models and held-out predictions", async ({
  page,
}) => {
  await page.goto("/models");
  await page.getByLabel("Target pollutant").selectOption("pm25");
  await page.getByLabel("Forecast lead").selectOption("24");
  await expect(
    page.getByRole("button", { name: "Random Forest", exact: true }),
  ).toBeVisible({ timeout: 30000 });
  await expect(page.locator("table").first().locator("tbody tr")).toHaveCount(
    3,
  );
  await page.getByRole("button", { name: "XGBoost", exact: true }).click();
  await expect(page.locator(".chart svg").first()).toBeVisible({
    timeout: 30000,
  });
  await expect(
    page.getByText("Held-out test split", { exact: true }),
  ).toBeVisible();
  await auditPopulatedChart(page, "models");
});
test("Workflow 4: filter real historical samples and export provenance CSV", async ({
  page,
}) => {
  await page.goto("/analytics");
  await page.getByLabel("Start date · UTC", { exact: true }).fill("2026-11-01");
  await page.getByLabel("End date · UTC, exclusive").fill("2026-11-08");
  await page.getByRole("button", { name: "Apply range" }).click();
  await expect(page.getByRole("button", { name: "Export CSV" })).toBeEnabled({
    timeout: 30000,
  });
  const pending = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export CSV" }).click();
  const file = await pending;
  const csv = await readFile((await file.path())!, "utf8");
  expect(csv).toContain("modelled_estimate");
  expect(csv).toContain("Open-Meteo");
  expect(csv).not.toContain("TEST FIXTURE");
  expect(csv.split("\n").length).toBeGreaterThan(24);
  await auditPopulatedChart(page, "history");
});
test("Workflow 5: create AQI rule, evaluate honestly and view genuine empty history", async ({
  page,
}) => {
  await page.goto("/alerts");
  await page.getByRole("button", { name: "Create alert", exact: true }).click();
  await page.getByLabel("Alert location").selectOption(locationId);
  await page.getByLabel("Alert metric").selectOption("aqi");
  await page.getByLabel("Threshold · index").fill("120");
  const created = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/v1/alerts") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Save alert rule" }).click();
  expect((await created).status()).toBe(201);
  await expect(page.locator("table").first()).toContainText("120");
  const evaluation = page.waitForResponse((r) =>
    r.url().endsWith("/alerts/evaluate"),
  );
  await page.getByRole("button", { name: "Evaluate now" }).click();
  const body = await (await evaluation).json();
  expect(
    body.data.rules.every((r: { status: string }) => r.status === "waiting"),
  ).toBeTruthy();
  await expect(
    page.getByText("No triggered events", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Edit", exact: true }).first().click();
  await page.getByLabel("Threshold · index").fill("130");
  await page.getByRole("button", { name: "Save alert rule" }).click();
  await expect(page.locator("table").first()).toContainText("130");
  await page
    .getByRole("button", { name: "Disable", exact: true })
    .first()
    .click();
  await expect(page.getByText("Disabled", { exact: true })).toBeVisible();
});
test("Workflow 6: explore a real location and inspect available data", async ({
  page,
}) => {
  await page.goto("/explore");
  await page.getByLabel("Search Indian cities").fill("New Delhi");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  const candidate = page
    .locator(".search-results button")
    .filter({ hasText: "New Delhi" })
    .first();
  await expect(candidate).toBeVisible({ timeout: 30000 });
  await candidate.click();
  await page.getByRole("link", { name: "View environmental overview" }).click();
  await expect(
    page.locator(".stat-card").first().locator(".stat-value"),
  ).toContainText(/\d/, { timeout: 30000 });
});
test("Account workflow: preferences persist, profile saves and authentication restores", async ({
  page,
}) => {
  await page.goto("/account");
  await page.getByLabel("Saved appearance").selectOption("light");
  await page.getByLabel("Event display timezone · IANA").fill("UTC");
  await page
    .getByLabel("Default location", { exact: true })
    .selectOption(locationId);
  await page.getByRole("button", { name: "Save account preferences" }).click();
  await expect(
    page.getByText("Preferences saved to your account."),
  ).toBeVisible();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(page.getByLabel("Event display timezone · IANA")).toHaveValue(
    "UTC",
  );
  await page
    .getByLabel("Display name", { exact: true })
    .fill("Phase 6 saved profile");
  await page.getByRole("button", { name: "Save profile", exact: true }).click();
  await expect(page.getByText("Profile saved to your account.")).toBeVisible();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in securely" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("button", { name: "Choose a city instead" }).click();
  await expect(
    page
      .locator("#main-content")
      .getByText("Phase 6 saved profile", { exact: true }),
  ).toBeVisible();
});
test("Admin workflow: real role protection, queue status and audit records", async ({
  page,
}) => {
  await page.goto("/admin");
  await expect(page.getByText("Administrator access required")).toBeVisible();
  const python =
    process.env.AEROSENSE_PYTHON ?? resolve("../.venv/Scripts/python.exe");
  execFileSync(
    python,
    ["-X", "utf8", "../backend/tests/workflow_support.py", email],
    { stdio: "pipe" },
  );
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Queue overview" }),
  ).toBeVisible({ timeout: 30000 });
  await expect(
    page.getByRole("heading", { name: "Audit history" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Queue ingestion", exact: true }),
  ).toBeEnabled();
  const ingestionQueued = page.waitForResponse(
    (r) =>
      r.url().endsWith("/admin/ingestion-jobs") &&
      r.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Queue ingestion", exact: true })
    .click();
  expect((await ingestionQueued).status()).toBe(202);
  await page.getByRole("button", { name: "Check queued job status" }).click();
  await expect(
    page.getByText(/Job .*: (queued|running|succeeded)/),
  ).toBeVisible();
  const trainingQueued = page.waitForResponse(
    (r) =>
      r.url().endsWith("/admin/training-jobs") &&
      r.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Queue research training", exact: true })
    .click();
  expect((await trainingQueued).status()).toBe(202);
});

test("New-city workflow: geocode, queue providers and display genuinely retrieved estimates", async ({
  page,
}) => {
  test.setTimeout(150000);
  await page.goto("/explore");
  await page.getByLabel("Search Indian cities").fill("Bengaluru");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  const candidate = page.locator(".search-results button").first();
  await expect(candidate).toBeVisible({ timeout: 30000 });
  await candidate.click();
  await page.getByRole("link", { name: "View environmental overview" }).click();
  await expect(
    page.locator(".stat-card").first().locator(".stat-value"),
  ).toContainText(/\d/, { timeout: 120000 });
  await expect(page.getByLabel("Data source kind")).toHaveValue(
    "modelled_estimate",
  );
  await expect(page.getByText("Concentration, with context")).toBeVisible();
});
