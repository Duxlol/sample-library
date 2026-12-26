import { documentDir, join } from "@tauri-apps/api/path";
import { open } from "@tauri-apps/plugin-dialog";
import { fetchFlStudioFolder } from "../api/client";

const CHOSEN = "FL Studio folder";

/** The folder that collections are copied to: the chosen one, or else the last one used. */
export async function findFlStudioFolder(): Promise<string> {
  return (
    localStorage.getItem(CHOSEN) ??
    (await fetchFlStudioFolder()) ??
    (await join(await documentDir(), "Klank"))
  );
}

/** Asks for another folder and remembers it. Gives null when the choice was cancelled. */
export async function chooseFlStudioFolder(): Promise<string | null> {
  const folder = await open({ directory: true, title: "Choose a folder for your collections" });
  if (folder !== null) localStorage.setItem(CHOSEN, folder);
  return folder;
}
