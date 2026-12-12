// Records the demo path as a storyboard of screenshots plus click positions.
// scripts/demo/compose.py turns that into the README GIF with zoom-in-on-click.
//
//   BASE=http://127.0.0.1:3140 OUT=/path/to/frames node scripts/record-demo.mjs
import { chromium } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const BASE = process.env.BASE ?? "http://127.0.0.1:3140";
const OUT = process.env.OUT ?? "demo-frames";
const W = 1280;
const H = 800;
mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ channel: "chrome" });
const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1, reducedMotion: "no-preference" });
const page = await ctx.newPage();
const steps = [];
let n = 0;

const shot = async (label) => {
  const file = `${String(n).padStart(2, "0")}-${label}.png`;
  await page.screenshot({ path: join(OUT, file) });
  return file;
};

async function center(loc) {
  await loc.scrollIntoViewIfNeeded();
  await page.waitForTimeout(250);
  const b = await loc.boundingBox();
  return { x: Math.round(b.x + b.width / 2), y: Math.round(b.y + b.height / 2), w: Math.round(b.width), h: Math.round(b.height) };
}

/** A click step: frame before, click, frame after. */
async function click(loc, caption, { settle = 500, hold = 1.0 } = {}) {
  const pt = await center(loc);
  const before = await shot("before");
  await loc.click();
  await page.waitForTimeout(settle);
  const after = await shot("after");
  steps.push({ kind: "click", before, after, click: pt, caption, hold });
  n++;
}

/** A still: just show what is on screen. */
async function still(caption, hold = 1.6) {
  const f = await shot("still");
  steps.push({ kind: "still", before: f, after: f, click: null, caption, hold });
  n++;
}

await page.goto(BASE + "/");
await page.evaluate(() => localStorage.setItem("rootline-role", "responder"));
await page.reload();
await page.waitForTimeout(600);
await still("Eight synthetic incidents. Every conclusion traces back to a record.", 2.4);

await click(page.getByRole("link", { name: "Open scenario 1" }), "Open an incident: the hour before the alert, on one time axis");
await page.waitForTimeout(500);
await still("Deploys and the alert are marked, so cause and effect line up by eye", 2.0);

await click(page.getByRole("link", { name: "Run investigation" }), "Run the investigation", { settle: 1500, hold: 0.2 });
await page.waitForTimeout(1600);
await still("Code finds the onsets. A model, when enabled, only interprets.", 1.2);
await page.getByRole("button", { name: "Replay" }).waitFor({ timeout: 15000 });
await page.waitForTimeout(700);
await still("Cause, confidence, and the reason for that confidence", 2.4);

await click(page.getByRole("button", { name: /^Open evidence 1 / }).first(), "Every claim is numbered. One click opens the raw record", { settle: 700, hold: 2.2 });
await page.keyboard.press("Escape");
await page.waitForTimeout(400);

const switchBtn = page.getByRole("button", { name: "Switch to approver" });
await switchBtn.scrollIntoViewIfNeeded();
await page.waitForTimeout(300);
await still("Changing a system waits for a human. A responder cannot approve", 1.8);
await click(switchBtn, "Switch to the approver role (a demo aid, not authentication)");
await click(page.getByRole("button", { name: /^Approve/ }), "Approving needs a written reason", { settle: 500, hold: 0.4 });
await page.getByLabel("Reason").fill("Errors began a minute after the deploy; rollback is the runbook step.");
await page.waitForTimeout(300);
await still("The decision, the role and the reason go on the audit trail", 1.8);
await click(page.getByRole("button", { name: "Approve and run" }), "Approved. The demo runs it in a simulator, so nothing real changes", { settle: 700, hold: 2.2 });

await page.goto(BASE + "/incidents/missing_telemetry/investigate");
await page.getByRole("button", { name: /skip to result/i }).click();
await page.getByRole("button", { name: "Replay" }).waitFor();
await page.waitForTimeout(600);
await still("When telemetry is missing, the right answer is inconclusive, not a guess", 2.8);

await page.goto(BASE + "/evaluation");
await page.waitForTimeout(700);
await still("Measured by code against known causes, with held-out scenarios and the caveats", 2.6);

writeFileSync(join(OUT, "storyboard.json"), JSON.stringify({ width: W, height: H, steps }, null, 1));
await browser.close();
console.log(`recorded ${steps.length} steps to ${OUT}`);
