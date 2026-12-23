// Captures the demo path as high-resolution screenshots, plus where each click and
// zoom lands. scripts/demo/video (Remotion) turns them into the README GIF and 4K MP4.
//
//   BASE=http://127.0.0.1:3160 node scripts/record-demo.mjs
import { chromium } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const BASE = process.env.BASE ?? "http://127.0.0.1:3160";
const VIDEO = join(import.meta.dirname, "../../../scripts/demo/video");
const SHOTS = join(VIDEO, "public/shots");
const W = 1280;
const H = 800;
mkdirSync(SHOTS, { recursive: true });

const browser = await chromium.launch({ channel: "chrome" });
const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 4, reducedMotion: "no-preference" });
const page = await ctx.newPage();
const shots = {};

const rect = async (loc) => {
  const b = await loc.boundingBox();
  return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) };
};
const reveal = async (loc, block = "nearest") => {
  await loc.evaluate((el, block) => el.scrollIntoView({ block }), block);
  await page.waitForTimeout(250);
};
/** Saves the screen; each entry of `marks` is a locator whose box is recorded. */
async function shot(name, marks = {}) {
  await page.waitForTimeout(350);
  const boxes = {};
  for (const [key, loc] of Object.entries(marks)) boxes[key] = await rect(loc);
  await page.screenshot({ path: join(SHOTS, `${name}.png`) });
  shots[name] = boxes;
}

await page.goto(BASE + "/incidents");
await page.evaluate(() => localStorage.setItem("rootline-role", "responder"));
await page.reload();
const open = page.getByRole("link", { name: "the bad deploy", exact: true });
await shot("home", { open });

await open.click();
const run = page.getByRole("link", { name: "Run investigation" });
await run.waitFor();
await shot("incident", { run });

await run.click();
await page.waitForTimeout(1200);
await shot("running");
await page.getByRole("button", { name: /skip to result/i }).click();
await page.getByRole("button", { name: "Replay" }).waitFor();
const cite = page.getByRole("button", { name: /^Open evidence 1 / }).first();
await shot("verdict", { verdict: page.getByRole("heading", { name: "Bad deploy" }), confidence: page.getByText(/High confidence/).first(), cite });

const timeline = page.getByRole("list", { name: "What happened, in order" });
await reveal(timeline, "center");
await shot("timeline", { timeline });

await reveal(cite, "center");
await shot("cite", { cite });
await cite.click();
const drawer = page.getByRole("dialog");
await drawer.waitFor();
await shot("drawer", { drawer });
await page.keyboard.press("Escape");
await drawer.waitFor({ state: "hidden" });

await page.getByRole("combobox", { name: "Demo role" }).click();
await page.getByRole("option", { name: /^Approver/ }).click();
const approve = page.getByRole("button", { name: /^Approve/ });
await reveal(approve, "center");
await shot("approve", { approve });
await approve.click();
await page.getByLabel("Reason").fill("Errors began a minute after the deploy.");
const confirm = page.getByRole("button", { name: "Approve and run" });
await reveal(confirm, "center");
await shot("reason", { reason: page.getByLabel("Reason"), confirm });
await confirm.click();
const done = page.getByRole("status").filter({ hasText: /Approved by approver at/ });
await done.waitFor();
await reveal(done, "center");
await shot("approved", { done });

await page.goto(BASE + "/incidents/missing_telemetry/investigate");
await page.getByRole("button", { name: /skip to result/i }).click();
await page.getByRole("button", { name: "Replay" }).waitFor();
await shot("inconclusive", { verdict: page.getByRole("heading", { name: "Inconclusive", exact: true }) });

writeFileSync(join(VIDEO, "src/shots.json"), JSON.stringify(shots, null, 1));
await browser.close();
console.log(`captured ${Object.keys(shots).length} screens`);
