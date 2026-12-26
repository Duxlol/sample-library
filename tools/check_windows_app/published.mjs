// Updates the published version, while it is open, to the new one. The other checks update from the
// same code, so only this one sees what the last version left behind. Needs WebView2's debugging
// port, see .github/workflows/windows-app.yml. Run on a throwaway machine:
// node published.mjs <published installer> <new installer> <folder of sounds> <screenshot folder>
import { execFileSync, spawn } from "node:child_process";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { importSounds, printStartTimes, runInstaller, waitFor } from "./steps.mjs";
import { connect } from "./window.mjs";

const [published, newInstaller, soundFolder, screenshotFolder] = process.argv
  .slice(2)
  .map((argument) => path.resolve(argument));
const settings = path.join(import.meta.dirname, "../../frontend/src-tauri/tauri.conf.json");
const { version } = JSON.parse(readFileSync(settings, "utf8"));
const folder = path.join(process.env.LOCALAPPDATA, "Klank");
const allSounds = `${readdirSync(soundFolder).length} sounds`;

async function openLibrary(screenshot) {
  const window = await connect();
  try {
    await waitFor("the library to open", () => window.shows(allSounds));
  } finally {
    await window.screenshot(path.join(screenshotFolder, `${screenshot}.png`));
  }
  return window;
}

runInstaller(published, ["/S"]);
await importSounds(path.join(folder, "backend"), path.join(folder, "data"), soundFolder);
spawn(path.join(folder, "Klank.exe"), { stdio: "ignore" });
await openLibrary("published-1-old");

// The same options as the update button. The button itself only accepts a signed release.
runInstaller(newInstaller, ["/P", "/R", "/UPDATE", "/ARGS", `/D=${folder}`]);
const window = await openLibrary("published-2-updated");
printStartTimes(folder);
await window.click("Settings");
await waitFor("the new version's number", () => window.shows(`Version ${version}`));
console.log("ok: the published version was updated, and kept its library");

execFileSync(path.join(folder, "uninstall.exe"), ["/S", "/DELETEAPPDATA"], { stdio: "inherit" });
await waitFor("everything to be removed", () => !existsSync(folder));
// The app's window would keep this script running.
process.exit();
