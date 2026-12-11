import { test, expect } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("https://tile.openstreetmap.org/**", (r) => r.abort());
});
test("current location uses rounded device coordinates and retrieves real provider results", async ({
  page,
  context,
}) => {
  test.setTimeout(90000);
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation({
    latitude: 28.613978,
    longitude: 77.20998,
    accuracy: 100,
  });
  await page.goto("/dashboard");
  await page
    .getByRole("button", { name: "Use my location", exact: true })
    .click();
  await expect(page.getByRole("dialog")).toBeVisible();
  const submitted = page.waitForRequest(
    (r) => r.url().endsWith("/locations/current") && r.method() === "POST",
  );
  await page
    .getByRole("button", { name: "Use current location", exact: true })
    .click();
  const body = (await submitted).postDataJSON();
  expect(body.latitude).toBe(28.61);
  expect(body.longitude).toBe(77.21);
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await expect(
    page.getByLabel("Selected location", { exact: true }),
  ).toHaveValue(/^point:28.61:77.21:/);
  await expect(
    page
      .locator(".stat-card")
      .filter({ hasText: "PM2.5" })
      .locator(".stat-value"),
  ).toContainText(/\d/, { timeout: 45000 });
  await expect(page.getByText("Concentration, with context")).toBeVisible();
  await expect(
    page.getByText(/Coordinates are rounded to about 1 km/).first(),
  ).toBeVisible();
});
test("denied permission leaves a working manual city choice", async ({
  page,
}) => {
  await page.addInitScript(() =>
    Object.defineProperty(navigator, "geolocation", {
      value: {
        getCurrentPosition: (
          _ok: unknown,
          fail: (e: { code: number }) => void,
        ) => fail({ code: 1 }),
      },
    }),
  );
  await page.goto("/dashboard");
  await page
    .getByRole("button", { name: "Use my location", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Use current location", exact: true })
    .click();
  await expect(page.getByRole("dialog")).toContainText(
    "Location access was declined",
  );
  await page.getByRole("button", { name: "Choose a city instead" }).click();
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await expect(
    page.getByLabel("Selected location", { exact: true }),
  ).toBeEnabled();
});
test("sign-in asks for location without automatically disclosing it", async ({
  page,
}) => {
  const envelope = (data: unknown) => ({
    data,
    meta: {
      status: "available",
      request_id: "EXPLICIT-TEST",
      generated_at: new Date().toISOString(),
      warnings: [],
      next_cursor: null,
    },
  });
  await page.route("**/api/v1/auth/refresh", (r) =>
    r.fulfill({
      status: 401,
      json: {
        error: { code: "UNAUTHORIZED", message: "EXPLICIT anonymous fixture" },
      },
    }),
  );
  await page.route("**/api/v1/auth/login", (r) =>
    r.fulfill({
      json: envelope({ access_token: "EXPLICIT-TEST-TOKEN", expires_in: 900 }),
    }),
  );
  await page.route("**/api/v1/users/me", (r) =>
    r.fulfill({
      json: envelope({
        id: "EXPLICIT-GEO-TEST-USER",
        email: "test-only@example.org",
        display_name: "EXPLICIT TEST ACCOUNT",
        role: "member",
        active: true,
      }),
    }),
  );
  await page.route("**/api/v1/users/me/preferences", (r) =>
    r.fulfill({
      json: envelope({
        theme: "dark",
        timezone: "Asia/Kolkata",
        default_location_id: null,
        aqi_standard_id: null,
        user_id: "EXPLICIT-GEO-TEST-USER",
      }),
    }),
  );
  let coordinatesSent = 0;
  page.on("request", (r) => {
    if (r.url().endsWith("/locations/current")) coordinatesSent++;
  });
  await page.goto("/account");
  await page.getByLabel("Email address").fill("test-only@example.org");
  await page
    .getByLabel("Password", { exact: true })
    .fill("EXPLICIT-TEST-password-123");
  await page
    .getByRole("button", { name: "Sign in securely", exact: true })
    .click();

  await expect(page.getByRole("dialog")).toBeVisible();
  expect(coordinatesSent).toBe(0);
  await page.getByRole("button", { name: "Choose a city instead" }).click();
  expect(coordinatesSent).toBe(0);
});
