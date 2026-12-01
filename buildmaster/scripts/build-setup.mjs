// Compiles the Setup installer from dist/win-unpacked with NSIS (makensis must be on PATH).
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
const { version } = JSON.parse(readFileSync("package.json", "utf8"));
execFileSync("makensis", ["-V2", `-DVERSION=${version}`, "build/installer.nsi"], { stdio: "inherit" });
