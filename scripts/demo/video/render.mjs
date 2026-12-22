// Renders the 4K MP4 and the README GIF from the captured screens.
import { execFileSync } from "node:child_process";
import { statSync } from "node:fs";

const assets = "../../../docs/assets";
const run = (cmd, args) => execFileSync(cmd, args, { stdio: "inherit" });

// 1920x1080 composition at scale 2 is a true 3840x2160 master.
run("npx", ["remotion", "render", "src/index.ts", "Demo", `${assets}/demo-4k.mp4`, "--scale=2", "--crf=20", "--image-format=png", "--muted"]);
// GitHub will not show a 4K GIF, so the GIF is rendered without grain or drift and scaled down.
run("npx", ["remotion", "render", "src/index.ts", "Demo", "out/gif-source.mp4", "--props={\"gif\":true}", "--crf=14", "--image-format=png", "--muted"]);
run("ffmpeg", ["-v", "error", "-y", "-i", "out/gif-source.mp4", "-filter_complex",
  "fps=10,scale=1120:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle",
  `${assets}/demo.gif`]);
for (const f of ["demo-4k.mp4", "demo.gif"]) console.log(f, (statSync(`${assets}/${f}`).size / 1e6).toFixed(1), "MB");
