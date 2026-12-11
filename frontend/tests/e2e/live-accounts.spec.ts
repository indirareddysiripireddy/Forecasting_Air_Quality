import { test, expect } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

test.skip(
  process.env.AEROSENSE_LIVE_ACCOUNTS !== "1",
  "Explicit deployment-verification opt-in required",
);

test("live registration, secure sessions, cloud preferences and owned alert lifecycle", async ({
  page,
  context,
  browser,
}) => {
  test.setTimeout(240000);
  const email = `deployment-check-${randomUUID()}@example.org`;
  const password = `${randomUUID()}-Verify!42`;
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route("https://tile.openstreetmap.org/**", (r) => r.abort());
  await page.goto("/account");
  await expect(
    page.getByRole("button", { name: "Create account", exact: true }),
  ).toBeVisible({ timeout: 45000 });
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await page
    .getByLabel("Display name", { exact: true })
    .fill("Deployment verification");
  await page.getByLabel("Email address", { exact: true }).fill(email);
  await page.locator("#auth-password").fill(password);
  const registered = page.waitForResponse(
    (r) =>
      r.url().endsWith("/auth/register") && r.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Create account & sign in", exact: true })
    .click();
  const registration = await registered;
  expect(registration.status()).toBe(201);
  const user = (await registration.json()).data;
  const cleanupPath = resolve("../.local/live-verification-users.json");
  const previous = JSON.parse(
    await readFile(cleanupPath, "utf8").catch(() => "[]"),
  );
  await writeFile(
    cleanupPath,
    JSON.stringify([...previous, { id: user.id, email }], null, 2),
  );
  await expect(page.getByRole("dialog")).toBeVisible({ timeout: 45000 });
  await page
    .getByRole("button", { name: "Choose a city instead", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Save account preferences", exact: true }),
  ).toBeVisible();
  const cookies = await context.cookies();
  const refresh = cookies.find((c) => c.name === "aerosense_refresh");
  expect(refresh?.httpOnly).toBe(true);
  expect(refresh?.secure).toBe(true);
  expect(refresh?.sameSite).toBe("Strict");
  const options = await page
    .getByLabel("Default location", { exact: true })
    .locator("option")
    .evaluateAll((options) =>
      options.map((o) => ({
        id: (o as HTMLOptionElement).value,
        name: o.textContent,
      })),
    );
  const city = options.find((o) => o.name === "Mumbai")!;
  expect(city).toBeTruthy();
  await page
    .getByLabel("Saved appearance", { exact: true })
    .selectOption("light");
  await page
    .getByLabel("Default location", { exact: true })
    .selectOption(city.id);
  await page
    .getByRole("button", { name: "Save account preferences", exact: true })
    .click();
  await expect(
    page.getByText("Preferences saved to your account.", { exact: true }),
  ).toBeVisible();
  await page.locator("#profile-name").fill("Verified cloud profile");
  await page.getByRole("button", { name: "Save profile", exact: true }).click();
  await expect(
    page.getByText("Profile saved to your account.", { exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByLabel("Saved appearance", { exact: true }),
  ).toHaveValue("light", { timeout: 45000 });
  await expect(
    page.getByLabel("Default location", { exact: true }),
  ).toHaveValue(city.id);
  await expect(page.locator("#profile-name")).toHaveValue(
    "Verified cloud profile",
  );
  await page.goto("/alerts");
  await page.getByRole("button", { name: "Create alert", exact: true }).click();
  await page.getByLabel("Alert metric", { exact: true }).selectOption("pm25");
  await page
    .getByLabel("Evidence data kind", { exact: true })
    .selectOption("modelled_estimate");
  await page.locator("#alert-threshold").fill("60");
  const created = page.waitForResponse(
    (r) => r.url().endsWith("/alerts") && r.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Save alert rule", exact: true })
    .click();
  const createdResponse = await created;
  expect(createdResponse.status()).toBe(201);
  const rule = (await createdResponse.json()).data;
  await expect(
    page.getByRole("button", { name: "Edit", exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Edit", exact: true }),
  ).toBeVisible({ timeout: 45000 });
  const evaluation = page.waitForResponse((r) =>
    r.url().endsWith("/alerts/evaluate"),
  );
  await page.getByRole("button", { name: "Evaluate now", exact: true }).click();
  expect((await evaluation).status()).toBe(200);
  await expect(
    page.getByRole("heading", { name: "Alert history", exact: true }),
  ).toBeVisible();
  // A second anonymous browser cannot read the first user's cloud preferences or rules.
  const anonymous = await browser.newContext();
  expect(
    (
      await anonymous.request.get(`${process.env.E2E_BASE_URL}/api/v1/alerts`)
    ).status(),
  ).toBe(401);
  expect(
    (
      await anonymous.request.get(
        `${process.env.E2E_BASE_URL}/api/v1/users/me/preferences`,
      )
    ).status(),
  ).toBe(401);
  expect(
    (
      await anonymous.request.patch(
        `${process.env.E2E_BASE_URL}/api/v1/alerts/${rule.id}`,
        { data: { enabled: false } },
      )
    ).status(),
  ).toBe(401);
  await anonymous.close();
  await page
    .getByRole("button", { name: "Delete PM25 alert", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Confirm delete", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Edit", exact: true }),
  ).toHaveCount(0);
  await page.goto("/account");
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Sign in securely", exact: true }),
  ).toBeVisible();
  await page.getByLabel("Email address", { exact: true }).fill(email);
  await page.locator("#auth-password").fill(password);
  await page
    .getByRole("button", { name: "Sign in securely", exact: true })
    .click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page
    .getByRole("button", { name: "Choose a city instead", exact: true })
    .click();
  await expect(page.locator("#profile-name")).toHaveValue(
    "Verified cloud profile",
  );
  await expect(
    page.getByLabel("Default location", { exact: true }),
  ).toHaveValue(city.id);
  await page.screenshot({
    path: resolve("../docs/verification/live_account.png"),
    fullPage: true,
  });
  expect(errors).toEqual([]);
});
