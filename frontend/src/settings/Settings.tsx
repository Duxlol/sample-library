import { isTauri } from "@tauri-apps/api/core";
import { useEffect, useEffectEvent } from "react";
import type { Import } from "../api/client";
import { ImportPanel } from "../imports/ImportPanel";
import { BackgroundSettings } from "./BackgroundSettings";
import { FlStudioFolderSetting } from "./FlStudioFolderSetting";
import { HotkeySetting } from "./HotkeySetting";
import { PlaybackSettings } from "./PlaybackSettings";
import { BUTTON, SettingGroup } from "./Setting";
import { VersionSetting } from "./VersionSetting";

interface Props {
  imports: Import[];
  running: boolean;
  problem: string | null;
  onRun: (action: () => Promise<Import | null>) => Promise<void>;
  onUpdateFound: () => void;
  onClose: () => void;
}

/** Takes the place of the list of sounds in the full window. */
export function Settings({ imports, running, problem, onRun, onUpdateFound, onClose }: Props) {
  const closeWithEsc = useEffectEvent((event: KeyboardEvent) => {
    if (event.key === "Escape") onClose();
  });
  useEffect(() => {
    const listener = (event: KeyboardEvent) => {
      closeWithEsc(event);
    };
    window.addEventListener("keydown", listener);
    return () => {
      window.removeEventListener("keydown", listener);
    };
  }, []);

  return (
    <main className="min-w-0 flex-1 overflow-y-auto px-7 py-5.5">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">Settings</h2>
        <button onClick={onClose} className={BUTTON}>
          Close
        </button>
      </div>
      <SettingGroup title="Sound folders">
        <ImportPanel imports={imports} running={running} problem={problem} onRun={onRun} />
      </SettingGroup>
      <SettingGroup title="Playing sounds">
        <PlaybackSettings />
      </SettingGroup>
      {isTauri() && (
        <>
          <SettingGroup title="DAW">
            <HotkeySetting />
            <FlStudioFolderSetting />
          </SettingGroup>
          <SettingGroup title="App">
            <BackgroundSettings />
            <VersionSetting onUpdateFound={onUpdateFound} />
          </SettingGroup>
        </>
      )}
    </main>
  );
}
