import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { errorMessage } from "../api/client";
import { Setting, Switch } from "./Setting";

export function BackgroundSettings() {
  return (
    <>
      <AppSwitch
        title="Keep running when I close the window"
        detail="Klank stays next to the clock, and the keys for the small window keep working."
        read="keeps_running"
        change={(keep) => invoke("set_keep_running", { keep })}
      />
      <AppSwitch
        title="Start Klank with Windows"
        detail="It starts next to the clock, without a window."
        read="starts_with_windows"
        change={(start) => invoke("set_start_with_windows", { start })}
      />
    </>
  );
}

interface Props {
  title: string;
  detail: string;
  /** The command that tells whether it is on. */
  read: string;
  change: (on: boolean) => Promise<void>;
}

/** A setting that the desktop app keeps, not the page. */
function AppSwitch({ title, detail, read, change }: Props) {
  const [on, setOn] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    invoke<boolean>(read)
      .then(setOn)
      .catch((reason: unknown) => {
        setError(errorMessage(reason));
      });
  }, [read]);

  return (
    <Setting title={title} detail={detail}>
      {on !== null && (
        <Switch
          label={title}
          on={on}
          onChange={(wanted) => {
            setError(null);
            change(wanted)
              .then(() => {
                setOn(wanted);
              })
              .catch((reason: unknown) => {
                setError(errorMessage(reason));
              });
          }}
        />
      )}
      {error && (
        <p role="alert" className="text-sm text-red-400">
          {error}
        </p>
      )}
    </Setting>
  );
}
