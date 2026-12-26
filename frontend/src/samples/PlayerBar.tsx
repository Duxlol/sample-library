import { isTauri } from "@tauri-apps/api/core";
import { useEffect, useState } from "react";
import { type Credit, fetchCredits, type Sample } from "../api/client";
import { ClickableWaveform } from "./ClickableWaveform";
import { goesInKit } from "../kit/slots";
import { kindColor } from "./kinds";
import { PlayButton } from "./PlayButton";
import { formatDuration } from "./timeScale";
import type { Player } from "./usePlayer";

interface Props {
  sample: Sample;
  projectBpm: number | null;
  player: Player;
  onDrag: () => void;
  onFindSimilar: () => void;
  onEdit: () => void;
  onCollect: () => void;
  onMakeKit: () => void;
  /** The user says that the unsure kind is right. */
  onConfirmKind: () => void;
}

const ACTION = "h-8 rounded-lg bg-raised px-3 whitespace-nowrap text-ink hover:bg-selected";
const TYPE_NAMES = { one_shot: "One-shot · ", loop: "Loop · ", unknown: "" };

const UNTAGGED_REASONS = {
  pending: "This sound is still waiting to be tagged.",
  analyzed: "The tagger was not sure what this is. Edit tags to say it yourself.",
  failed: "The tagger could not read this sound.",
};

/** The selected sound, at the bottom of the window. */
export function PlayerBar({
  sample,
  projectBpm,
  player,
  onDrag,
  onFindSimilar,
  onEdit,
  onCollect,
  onMakeKit,
  onConfirmKind,
}: Props) {
  const license = useLicense(sample.id);
  const color = kindColor(sample.category);

  return (
    <footer
      aria-label="Selected sound"
      className="flex shrink-0 items-center gap-4 bg-bar px-5 py-3.5"
    >
      <PlayButton sample={sample} player={player} className="size-14" />
      <div className="min-w-0 flex-2 text-sm text-soft">
        <h2 className="truncate text-xl font-bold text-ink" title={sample.filepath}>
          {sample.filename}
        </h2>
        <p className="truncate">
          {TYPE_NAMES[sample.sample_type]}
          {formatDuration(sample.duration_ms)} · {previewSpeed(sample, projectBpm)}
          <span>{license}</span>
        </p>
        {sample.category === null && <p>{UNTAGGED_REASONS[sample.analysis_status]}</p>}
        {sample.category_unsure && (
          <p>
            Not sure this is {sample.sub_category ?? sample.category}.{" "}
            <button onClick={onConfirmKind} className="underline">
              Yes, it is
            </button>
          </p>
        )}
        <div className="mt-1.5 flex gap-1.5">
          <button onClick={onFindSimilar} className={ACTION}>
            Find similar
          </button>
          <button onClick={onEdit} className={ACTION}>
            Edit tags
          </button>
          <button onClick={onCollect} className={ACTION}>
            Collect
          </button>
          {goesInKit(sample) && (
            <button onClick={onMakeKit} className={`${ACTION} max-[800px]:hidden`}>
              Make a kit
            </button>
          )}
        </div>
        {player.failed && <p className="text-red-400">This sound could not be played.</p>}
      </div>
      <div className="relative h-14 min-w-0 flex-1 max-[990px]:hidden">
        <ClickableWaveform
          sampleId={sample.id}
          color={color}
          progress={player.progress}
          onPlayFrom={(position) => {
            player.play(sample, position);
          }}
        />
      </div>
      {isTauri() && (
        <div
          draggable
          onDragStart={(event) => {
            event.preventDefault();
            onDrag();
          }}
          className="flex h-14 shrink-0 cursor-grab items-center rounded-xl px-5 font-bold text-window"
          style={{ backgroundColor: color }}
        >
          {/* In the usual window, the buttons need the room of the last words. */}
          Drag<span className="max-[1120px]:hidden">&nbsp;into your project</span>
        </div>
      )}
    </footer>
  );
}

function previewSpeed({ sample_type, bpm }: Sample, projectBpm: number | null): string {
  if (sample_type !== "loop" || projectBpm === null) return "";
  return bpm
    ? `Previewing at ${String(projectBpm)} BPM · `
    : "BPM unknown, plays at its own speed · ";
}

function useLicense(sampleId: number): string {
  const [license, setLicense] = useState("");

  useEffect(() => {
    const request = new AbortController();
    fetchCredits(sampleId, request.signal)
      .then((credits) => {
        setLicense(credits.length > 0 ? credits.map(describe).join(" · ") : "License unknown");
      })
      .catch(() => {
        if (!request.signal.aborted) setLicense("The license could not be loaded");
      });
    return () => {
      request.abort();
    };
  }, [sampleId]);

  return license;
}

function describe(credit: Credit): string {
  return `“${credit.title ?? "Untitled"}” by ${credit.author ?? "unknown"}, ${credit.license_id}`;
}
