import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("https://tile.openstreetmap.org/**", (r) => r.abort());
});

test("Stitch landing contains all six capabilities, real telemetry and research workflow", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator(".landing-features article")).toHaveCount(6);
  await expect(page.locator(".science-steps article")).toHaveCount(4);
  await expect(page.locator(".technology-item")).toHaveCount(8);
  await expect(
    page.getByRole("heading", { name: "Live City Telemetry Preview" }),
  ).toBeVisible();
  await expect(page.locator(".telemetry-city")).toHaveCount(2);
});

test("city comparison preserves pollutant units and supports changing the second city", async ({
  page,
}) => {
  test.setTimeout(90000);
  await page.goto("/explore");
  const panel = page.locator("section.panel").filter({
    has: page.getByRole("heading", {
      name: "City & Location Comparison",
      exact: true,
    }),
  });
  await expect(panel.locator("tbody tr")).toHaveCount(6, { timeout: 60000 });
  await expect(panel.locator("tbody")).toContainText("mg/m³");
  await expect(panel.locator("tbody")).toContainText("µg/m³");
  const choices = await page
    .getByLabel("Comparison city", { exact: true })
    .locator("option")
    .evaluateAll((options) =>
      options.map((o) => ({
        value: (o as HTMLOptionElement).value,
        label: o.textContent,
      })),
    );
  const mumbai = choices.find((c) => c.label?.includes("Mumbai"));
  expect(mumbai).toBeTruthy();
  await page
    .getByLabel("Comparison city", { exact: true })
    .selectOption(mumbai!.value);
  await expect(panel.locator("thead")).toContainText("Mumbai");
  await expect(panel.locator("tbody tr")).toHaveCount(6, { timeout: 60000 });
});
