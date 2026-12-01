// Static export for the desktop app. Route handlers can't be exported, so the /api folder is moved aside
// for the duration of the build (the desktop shell implements /api/ai itself) and always restored.
import { execSync } from "node:child_process";
import { existsSync, renameSync, rmSync } from "node:fs";

const api = "src/app/api", parked = "src/api.__desktop_build__";
if (existsSync(parked)) renameSync(parked, api); // recover from an interrupted build
rmSync(".next", { recursive: true, force: true });
renameSync(api, parked);
try {
  execSync("npx next build", { stdio: "inherit", env: { ...process.env, DESKTOP: "1" } });
} finally {
  renameSync(parked, api);
  rmSync(".next", { recursive: true, force: true }); // don't leave export artefacts for `next dev`
}
