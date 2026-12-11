import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("https://tile.openstreetmap.org/**", (r) => r.abort());
});

test("published research has real scores, backtest charts and SHAP explanations", async ({
  page,
}) => {
  await page.goto("/models");
  await expect(
    page.getByText("Published research report", { exact: false }),
  ).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(3);
  await expect(
    page.getByRole("img", { name: /Actual versus predicted/ }),
  ).toBeVisible();
  await page.getByLabel("Target pollutant").selectOption("pm10");
  await expect(page.locator("tbody tr")).toHaveCount(3);
  await page.goto("/insights");
  await expect(page.locator(".shap-row")).toHaveCount(10);
  await expect(
    page.getByText(/Published New Delhi research explanations/),
  ).toBeVisible();
});

test("browser alert rules save, survive reload and delete without pretending background delivery", async ({
  page,
}) => {
  await page.goto("/alerts");
  await expect(
    page.getByLabel("Selected location", { exact: true }),
  ).not.toHaveValue("");
  await page.getByLabel("Threshold (µg/m³)").fill("71");
  await page
    .getByRole("button", { name: "Save browser alert", exact: true })
    .click();
  await expect(
    page.getByRole("status").filter({ hasText: "Rule saved" }),
  ).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await expect(page.locator("tbody")).toContainText("71");
  await page.reload();
  await expect(page.locator("tbody")).toContainText("71");
  await page.getByRole("button", { name: /Delete .* rule/ }).click();
  await expect(page.locator("tbody")).toContainText("Save your first rule");
  await expect(
    page.getByText(/no account, background monitoring, email or push delivery/),
  ).toBeVisible();
});

test("home city persists and appearance works in the personal browser workspace", async ({
  page,
}) => {
  await page.goto("/account");
  await expect(
    page.getByLabel("Selected city", { exact: true }),
  ).not.toHaveValue("");
  const cities = await page
    .getByLabel("Selected city", { exact: true })
    .locator("option")
    .evaluateAll((options) =>
      options.map((o) => ({
        value: (o as HTMLOptionElement).value,
        text: o.textContent,
      })),
    );
  const city = cities.find((c) => c.text?.includes("Mumbai"));
  expect(city).toBeTruthy();
  await page
    .getByLabel("Selected city", { exact: true })
    .selectOption(city!.value);
  await page
    .getByRole("button", { name: "Save home city", exact: true })
    .click();
  await expect(
    page.getByRole("status").filter({ hasText: "Home city saved" }),
  ).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Selected city", { exact: true })).toHaveValue(
    city!.value,
  );
  await page
    .getByRole("button", { name: "Switch to light mode", exact: true })
    .last()
    .click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});

test("public diagnostics use actual provider responses and export working JSON", async ({
  page,
}) => {
  test.setTimeout(90000);
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/admin");
  await expect(page.locator("tbody tr")).toHaveCount(9, { timeout: 60000 });
  await expect(page.locator("tbody")).toContainText("Open-Meteo");
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export diagnostics JSON" }).click();
  expect((await download).suggestedFilename()).toBe(
    "aerosense-provider-diagnostics.json",
  );
  expect(errors).toEqual([]);
});
