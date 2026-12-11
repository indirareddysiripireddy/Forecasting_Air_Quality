import { chromium } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

const base = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3002";
const out = resolve(
  process.env.VERIFY_OUTPUT_DIR ?? "../docs/verification/public-sections",
);
await mkdir(out, { recursive: true });
const browser = await chromium.launch({ channel: "msedge", headless: true });
const report = [];
try {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
  });
  await context.route("https://tile.openstreetmap.org/**", (r) => r.abort());
  const page = await context.newPage();
  const errors = [];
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
    const response = await page.goto(base + path);
    await page.getByRole("heading", { level: 1 }).first().waitFor();
    await page.waitForTimeout(1600);
    const scan = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    await page.screenshot({
      path: resolve(out, `${path.slice(1) || "landing"}.png`),
      fullPage: true,
    });
    const desktopOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > innerWidth,
    );
    await page
      .getByRole("button", { name: "Switch to light mode", exact: true })
      .first()
      .click();
    const lightScan = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    await page.setViewportSize({ width: 390, height: 844 });
    const mobileOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > innerWidth,
    );
    report.push({
      path,
      status: response.status(),
      desktopOverflow,
      mobileOverflow,
      accessibility: scan.violations.map((v) => ({
        id: v.id,
        impact: v.impact,
        targets: v.nodes.map((n) => n.target),
      })),
      lightAccessibility: lightScan.violations.map((v) => ({
        id: v.id,
        impact: v.impact,
        targets: v.nodes.map((n) => n.target),
      })),
    });
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page
      .getByRole("button", { name: "Switch to dark mode", exact: true })
      .first()
      .click();
  }
  const result = {
    base,
    checked_at: new Date().toISOString(),
    pages: report,
    pageErrors: errors,
  };
  await writeFile(resolve(out, "report.json"), JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result, null, 2));
  if (
    errors.length ||
    report.some(
      (r) =>
        r.status !== 200 ||
        r.desktopOverflow ||
        r.mobileOverflow ||
        r.accessibility.length ||
        r.lightAccessibility.length,
    )
  )
    process.exitCode = 1;
} finally {
  await browser.close();
}
