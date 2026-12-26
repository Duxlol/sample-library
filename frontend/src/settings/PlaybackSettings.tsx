import { usePlayback } from "../samples/usePlayback";
import { Setting, Switch } from "./Setting";

export function PlaybackSettings() {
  const [{ volume, repeatLoops }, change] = usePlayback();
  return (
    <>
      <Setting title="Preview volume" detail="Only for listening here. Your files stay the same.">
        <input
          type="range"
          aria-label="Preview volume"
          min={0}
          max={100}
          value={volume}
          onChange={(event) => {
            change({ volume: Number(event.target.value) });
          }}
          className="w-44 accent-ink"
        />
      </Setting>
      <Setting title="Repeat loops" detail="A loop plays on until you stop it.">
        <Switch
          label="Repeat loops"
          on={repeatLoops}
          onChange={(on) => {
            change({ repeatLoops: on });
          }}
        />
      </Setting>
    </>
  );
}
