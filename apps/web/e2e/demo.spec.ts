import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

/** The recruiter's path: open an incident, run it, check a citation, approve the fix. */

const isMobile = (name: string) => name === "mobile";

async function pickRole(page: Page, role: "Viewer" | "Responder" | "Approver") {
  await page.getByRole("combobox", { name: "Demo role" }).click();
  await page.getByRole("option", { name: new RegExp(`^${role}`) }).click();
}

async function finishRun(page: Page) {
  await page.getByRole("button", { name: /skip to result/i }).click();
  await expect(page.getByRole("button", { name: "Replay" })).toBeVisible();
}

test("the queue lists all eight incidents and says it is a replay", async ({ page }) => {
  await page.goto("/incidents");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Incidents");
  await expect(page.getByRole("contentinfo")).toContainText("Replay demo");
  await expect(page.getByText("8 of 8")).toBeVisible();
});

test("the landing page leads to an investigation and opens a record", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Find what broke. Check every claim.");
  const records = page.getByRole("group", { name: "Claims from the recorded run" });
  const second = records.getByRole("button").nth(1);
  await second.click();
  await expect(second).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("region", { name: "Raw record" })).toContainText("met:checkout:error_rate:053");
  await page.getByRole("link", { name: "Run an investigation" }).first().click();
  await expect(page).toHaveURL(/incidents\/bad_deploy$/);
});

test("filters narrow the list and can be cleared", async ({ page }) => {
  await page.goto("/incidents");
  await page.getByLabel("Filter incidents").fill("zzz-no-such-thing");
  await expect(page.getByRole("heading", { name: "No incidents match" })).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByText("8 of 8")).toBeVisible();
});

test("scenario 1: run, open a citation, and see the evidence record", async ({ page }, info) => {
  await page.goto("/incidents");
  await page.getByRole("link", { name: "the bad deploy", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Bad checkout deploy");
  await page.getByRole("link", { name: "Run investigation" }).click();
  await finishRun(page);

  if (isMobile(info.project.name)) await page.getByRole("button", { name: "Report", exact: true }).click();
  await expect(page.getByText("Most likely cause", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Bad deploy" })).toBeVisible();
  await expect(page.getByText(/High confidence/)).toBeVisible();

  await page.getByRole("button", { name: /^Open evidence 1 / }).first().click();
  const drawer = page.getByRole("dialog");
  await expect(drawer).toBeVisible();
  await expect(drawer).toContainText("Raw record");
  await page.keyboard.press("Escape");
  await expect(drawer).toBeHidden();
});

test("a write action waits for an approver, and a reason is required", async ({ page }, info) => {
  await page.goto("/incidents/bad_deploy/investigate");
  await finishRun(page);
  if (isMobile(info.project.name)) await page.getByRole("button", { name: "Report", exact: true }).click();

  await pickRole(page, "Responder");
  await expect(page.getByText(/waiting for an approver/i)).toBeVisible();
  await expect(page.getByRole("button", { name: /^Approve/ })).toHaveCount(0);

  await pickRole(page, "Approver");
  await page.getByRole("button", { name: /^Approve/ }).click();
  const confirm = page.getByRole("button", { name: "Approve and run" });
  await expect(confirm).toBeDisabled();
  await page.getByLabel("Reason").fill("Errors began a minute after the deploy.");
  await confirm.click();

  await expect(page.getByRole("status").filter({ hasText: /Approved by approver at/ })).toBeVisible();
  await expect(page.getByText(/nothing in a real system was changed/i)).toBeVisible();
});

test("the finding can be copied for a handover, and the timeline is in time order", async ({ page, context }, info) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/incidents/bad_deploy/investigate");
  await finishRun(page);
  await page.getByRole("button", { name: "Copy summary" }).click();
  await expect(page.getByRole("button", { name: "Copied" })).toBeVisible();
  const text = await page.evaluate(() => navigator.clipboard.readText());
  expect(text).toContain("Result: Bad deploy");
  if (isMobile(info.project.name)) await page.getByRole("button", { name: "Report", exact: true }).click();
  const times = page.getByRole("list", { name: "What happened, in order" }).getByRole("listitem");
  await expect(times.first()).toContainText("8 min before");
  await expect(times.last()).toContainText("at alert");
});

test("scenario 7: the deploy is set aside and the dependency is named", async ({ page }, info) => {
  await page.goto("/incidents/misleading_deploy/investigate");
  await finishRun(page);
  if (isMobile(info.project.name)) await page.getByRole("button", { name: "Report", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Dependency failure" })).toBeVisible();
  await expect(page.getByText("Looked guilty, set aside")).toBeVisible();
});

test("scenario 8: inconclusive is shown as a valid result, not an error", async ({ page }, info) => {
  await page.goto("/incidents/missing_telemetry/investigate");
  await finishRun(page);
  if (isMobile(info.project.name)) await page.getByRole("button", { name: "Report", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Inconclusive", exact: true })).toBeVisible();
  await expect(page.getByText(/valid outcome, not a failure/i)).toBeVisible();
  await expect(page.getByText(/None offered/)).toBeVisible();
  await expect(page.getByText("No data").first()).toBeVisible();
  await expect(page.getByRole("button", { name: /^Approve/ })).toHaveCount(0);
});

test("a viewer cannot start an investigation", async ({ page }) => {
  await page.goto("/incidents/bad_deploy");
  await pickRole(page, "Viewer");
  await expect(page.getByRole("button", { name: "Run investigation" })).toBeDisabled();
  await expect(page.getByRole("link", { name: "Run investigation" })).toHaveCount(0);
});

test("unknown incidents get a designed not-found page", async ({ page }) => {
  const res = await page.goto("/incidents/nope");
  expect(res?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: /does not exist/i })).toBeVisible();
});

test("evaluation shows development and held-out results apart, with the caveat", async ({ page }) => {
  await page.goto("/evaluation");
  await expect(page.getByRole("heading", { name: /Development scenarios/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: /Held-out scenarios/ })).toBeVisible();
  await expect(page.getByRole("note")).toContainText("Read these numbers carefully");
});

test("health says plainly that the demo has no API", async ({ page }) => {
  await page.goto("/health");
  await expect(page.getByText("No API connected")).toBeVisible();
});

test("keyboard: skip link works and Ctrl+K opens search", async ({ page }, info) => {
  test.skip(isMobile(info.project.name), "keyboard shortcut is a desktop affordance");
  await page.goto("/incidents");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: /skip to main content/i })).toBeFocused();
  await page.keyboard.press("Control+k");
  await expect(page.getByPlaceholder(/search incidents/i)).toBeVisible();
  await page.keyboard.type("memory");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/memory_leak/);
});

for (const path of ["/", "/incidents", "/about", "/evaluation", "/incidents/bad_deploy", "/incidents/missing_telemetry/investigate"]) {
  test(`no serious accessibility violations on ${path}`, async ({ page }) => {
    await page.goto(path);
    if (path.endsWith("/investigate")) await finishRun(page);
    await page.waitForTimeout(700); // let entrance animations finish so contrast is measured at full opacity
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
    const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(" | ")}`)).toEqual([]);
  });
}
