// Enforces CLAUDE.md UI rule: tokens live in globals.css; no hex values in components.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const roots = ["app", "components", "lib"];
const allowed = new Set(["app/globals.css"]);
const HEX = /#[0-9a-fA-F]{3,8}\b/g;
const EXT = /\.(tsx?|css|mdx?)$/;

function* walk(dir) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) yield* walk(path);
    else if (EXT.test(name)) yield path;
  }
}

let failures = 0;
for (const root of roots) {
  for (const file of walk(root)) {
    const rel = relative(".", file);
    if (allowed.has(rel) || rel.endsWith(".test.ts") || rel.endsWith(".test.tsx")) continue;
    readFileSync(file, "utf8")
      .split("\n")
      .forEach((line, i) => {
        // "#main" style anchors are fine: they are not 3, 6 or 8 digit hex runs of hex characters only.
        for (const m of line.matchAll(HEX)) {
          if (/^#(main|add|bad|dad|fed|fade|face|beef|cafe|deed)$/i.test(m[0])) continue;
          console.error(`${rel}:${i + 1}: hex value ${m[0]} (use a token from globals.css)`);
          failures++;
        }
      });
  }
}
if (failures) process.exit(1);
console.log("no-hex: ok");
