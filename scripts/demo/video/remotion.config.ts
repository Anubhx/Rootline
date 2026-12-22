import { existsSync } from "node:fs";
import { Config } from "@remotion/cli/config";

// Use an installed Chrome when there is one: the downloaded headless shell does not start on every Mac.
const chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
if (existsSync(chrome)) {
  Config.setBrowserExecutable(chrome);
  Config.setChromeMode("chrome-for-testing");
}
