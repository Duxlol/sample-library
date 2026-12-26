import { isTauri } from "@tauri-apps/api/core";
import { useEffect, useEffectEvent, useState } from "react";
import { errorMessage, recordDrag, type Sample } from "../api/client";
import { type Project, projectBpm } from "../project/useProject";
import { dragFiles } from "../samples/dragFiles";
import { Choice, Tempo } from "../samples/FilterSentence";
import { KEYS } from "../samples/keys";
import { PlayIcon } from "../samples/PlayButton";
import { usePlayer } from "../samples/usePlayer";
import { KitRow } from "./KitRow";
import { filled } from "./slots";
import { useBeat } from "./useBeat";
import type { KitState } from "./useKit";

const USUAL_BPM = 120;
const BUTTON =
  "h-9 rounded-lg bg-raised px-3 whitespace-nowrap hover:bg-selected disabled:opacity-50";

interface Props {
  kit: KitState;
  project: Project;
  onProject: (changes: Partial<Project>) => void;
  onClose: () => void;
}

/** Takes the place of the list of sounds in the full window. */
export function KitMaker({ kit, project, onProject, onClose }: Props) {
  const { pieces, kept } = kit;
  const parts = filled(pieces ?? []);
  const beat = useBeat(parts, projectBpm(project) ?? USUAL_BPM);
  const player = usePlayer(null, "");
  const [lastPlayed, setLastPlayed] = useState<number | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  const playOne = (sample: Sample, position = 0) => {
    beat.stop();
    setLastPlayed(sample.id);
    player.play(sample, position);
  };
  const toggleBeat = () => {
    player.stop();
    if (beat.playing) beat.stop();
    else if (parts.length > 0) beat.start();
  };
  const drag = (samples: Sample[]) => {
    setProblem(null);
    beat.stop();
    player.stop();
    const remember = () => {
      Promise.all(samples.map(({ id }) => recordDrag(id))).catch((reason: unknown) => {
        setProblem(`The kit could not be added to recently used: ${errorMessage(reason)}`);
      });
    };
    dragFiles(samples, remember).catch((reason: unknown) => {
      setProblem(`The kit could not be dragged: ${errorMessage(reason)}`);
    });
  };

  const start = useEffectEvent(() => {
    if (!pieces) void kit.renew();
  });
  useEffect(() => {
    start();
  }, []);

  const handleKey = useEffectEvent((event: KeyboardEvent) => {
    if (event.key === "Escape") onClose();
    if (event.key !== " " || event.target instanceof HTMLButtonElement) return;
    if (event.target instanceof HTMLInputElement || event.target instanceof HTMLSelectElement) {
      return;
    }
    event.preventDefault();
    toggleBeat();
  });
  useEffect(() => {
    const listener = (event: KeyboardEvent) => {
      handleKey(event);
    };
    window.addEventListener("keydown", listener);
    return () => {
      window.removeEventListener("keydown", listener);
    };
  }, []);

  const shownProblem = problem ?? kit.error ?? beat.error;
  return (
    <main className="flex min-w-0 flex-1 flex-col">
      <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-7 py-5.5">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-bold">Kit maker</h2>
          <button onClick={onClose} className={BUTTON}>
            Close
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-x-1.5 text-soft">
          Four sounds that go together, played at
          <Tempo
            label="Project BPM"
            value={project.bpm}
            placeholder={String(USUAL_BPM)}
            onType={(bpm) => {
              onProject({ bpm });
            }}
          />
          BPM, with a bass in
          <Choice
            label="Project key"
            value={project.key}
            onPick={(key) => {
              onProject({ key });
            }}
          >
            <option value="">any key</option>
            {KEYS.map((key) => (
              <option key={key}>{key}</option>
            ))}
          </Choice>
        </div>
        {(shownProblem ?? player.failed) && (
          <p role="alert" className="text-red-400">
            {shownProblem ?? "This sound could not be played."}
          </p>
        )}
        <ul className="flex flex-col gap-2">
          {pieces?.map(({ slot, sample }) => (
            <KitRow
              key={slot}
              slot={slot}
              sample={sample}
              kept={sample !== null && kept.includes(sample.id)}
              progress={sample?.id === lastPlayed ? player.progress : undefined}
              onPlay={(position) => {
                if (sample) playOne(sample, position);
              }}
              onDrag={() => {
                if (sample) drag([sample]);
              }}
              onKeep={() => {
                if (sample) kit.toggleKept(sample.id);
              }}
              onSwap={() => {
                void kit.swap(slot).then((swapped) => {
                  // During the beat, the new sound joins in.
                  if (swapped && !beat.playing) playOne(swapped);
                });
              }}
            />
          ))}
        </ul>
        {pieces && parts.length === 0 && (
          <p className="text-soft">
            Kits are made from sounds that are tagged. If Klank is still tagging your library, try
            again in a moment.
          </p>
        )}
      </div>
      <footer aria-label="Kit" className="flex shrink-0 items-center gap-2 bg-bar px-5 py-3.5">
        <button
          aria-label={beat.playing ? "Stop the kit" : "Play the kit"}
          disabled={parts.length === 0}
          onClick={toggleBeat}
          className="mr-2 grid size-14 shrink-0 place-items-center rounded-full bg-ink text-window disabled:opacity-50"
        >
          <PlayIcon playing={beat.playing} />
        </button>
        <button
          disabled={parts.length > 0 && parts.every(({ sample }) => kept.includes(sample.id))}
          onClick={() => {
            player.stop();
            void kit.renew();
          }}
          className={`${BUTTON} h-11 px-5 font-semibold`}
        >
          New kit
        </button>
        <button disabled={!kit.canGoBack} onClick={kit.goBack} className={`${BUTTON} h-11`}>
          Back
        </button>
        {isTauri() && parts.length > 0 && (
          <div
            draggable
            onDragStart={(event) => {
              event.preventDefault();
              drag(parts.map(({ sample }) => sample));
            }}
            className="ml-auto flex h-14 shrink-0 cursor-grab items-center rounded-xl bg-ink px-5 font-bold text-window"
          >
            Drag the whole kit
          </div>
        )}
      </footer>
    </main>
  );
}
