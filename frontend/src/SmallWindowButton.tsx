import { invoke } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { errorMessage } from "./api/client";

/** Opens the small window, for when its hotkey is forgotten or does not work. */
export function SmallWindowButton() {
  const [hotkeyWorks, setHotkeyWorks] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    invoke<[string, boolean]>("hotkey")
      .then(([, works]) => {
        setHotkeyWorks(works);
      })
      .catch((reason: unknown) => {
        setError(errorMessage(reason));
      });
  }, []);

  return (
    <div className="text-sm">
      <button
        title="A small window that stays on top of other programs"
        onClick={() => {
          setError(null);
          invoke("show_small_window").catch((reason: unknown) => {
            setError(errorMessage(reason));
          });
        }}
        className="block h-9 w-full rounded-lg bg-raised text-base hover:bg-selected"
      >
        Small window
      </button>
      {!hotkeyWorks && (
        <p className="px-3 pt-1 text-red-400">
          Another program uses its hotkey. Choose other keys in Settings.
        </p>
      )}
      {error && (
        <p role="alert" className="px-3 pt-1 text-red-400">
          {error}
        </p>
      )}
    </div>
  );
}
