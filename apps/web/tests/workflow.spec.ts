import { test, expect } from "@playwright/test";
import path from "node:path";
test("ZIP intake, downloads and rejection", async ({ page }) => {
  await page.goto("/#New%20investigation");
  await page.getByText("Upload ZIP").click();
  const input = page.locator("input[type=file]");
  await input.setInputFiles({
    name: "invalid.zip",
    mimeType: "application/zip",
    buffer: Buffer.from("bad"),
  });
  await page.getByText("Inspect sources").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Invalid archive");
  await input.setInputFiles(
    path.resolve("../../artifacts/bundles/06-schema.zip"),
  );
  await page.getByText("Inspect sources").click();
  await expect(page.getByText("schemas/contract.json")).toBeVisible();
  await page.getByText("Start investigation").click();
  await expect(
    page.getByText(/Producer and consumer data contracts diverged/).first(),
  ).toBeVisible();
  for (const link of ["Package JSON", "Markdown", "Trace", "Usage"]) {
    const [file] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("link", { name: link, exact: true }).click(),
    ]);
    expect(await file.failure()).toBeNull();
  }
  await page.getByRole("link", { name: "Review", exact: true }).click();
  await page.getByLabel("Reviewer").fill("QA");
  await page.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(page.getByText("Rejected", { exact: true })).toBeVisible();
});
test("overview, mobile and review workflow", async ({ page }, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Incident overview" }),
  ).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.keyboard.press("Control+k")
  await expect(page.getByRole("dialog")).toBeVisible()
  await page.keyboard.press("Escape")
  for (const width of [1440, 1280, 1024, 768, 375, 390]) {
    await page.setViewportSize({ width, height: 900 });
    await page.screenshot({
      path: info.outputPath("overview" + width + ".png"),
    });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
  }
  await page.getByText("New investigation", { exact: true }).click();
  await page.getByRole("button", { name: /Order ingestion stalled/ }).click();
  await expect(page.getByText(/Detected sources/)).toBeVisible();
  await page.getByText("Start investigation").click();
  await expect(page.getByRole("heading", { name: "Root cause" })).toBeVisible();
  await page.setViewportSize({ width: 1366, height: 880 });
  await page.screenshot({ path: info.outputPath("case.png") });
  await page.getByRole("button", { name: /EV-1-/ }).first().click();
  await expect(page.locator("dialog pre")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByText("Review recommendation").click();
  await page.getByLabel("Reviewer").fill("QA");
  await page
    .getByRole("button", { name: "Request more investigation" })
    .click();
  await expect(page.getByLabel("Run", { exact: true })).toHaveValue("2");
  await page.getByText("Review recommendation").click();
  await page.getByLabel("Reviewer").fill("QA");
  await page.getByRole("button", { name: "Approve recommendation" }).click();
  await expect(page.getByText("Approved", { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByText("Approved", { exact: true })).toBeVisible();
  await expect(page.getByText("PROPOSED — NOT APPLIED")).toBeVisible();
  expect(errors).toEqual([]);
});
test("manual signal", async ({ page }) => {
  await page.goto("/#New%20investigation");
  await page.getByText("Manual signal").click();
  await page.getByLabel("Incident name").fill("Unknown signal");
  await page.getByLabel("Abnormal signal").fill("Unusual readings");
  await page.getByText("Inspect signal").click();
  await page.getByText("Start investigation").click();
  await expect(page.getByText("Inconclusive", { exact: true })).toBeVisible();
});
