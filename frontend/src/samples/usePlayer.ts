import { isTauri } from "@tauri-apps/api/core";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { useCallback, useEffect, useRef, useState } from "react";
import { audioUrl, type Sample } from "../api/client";
import { type Playback, usePlayback } from "./usePlayback";

export interface Player {
  /** Play a sound from a position (0 to 1), or its start. Whatever was playing stops at once. */
  play: (sample: Sample, position?: number) => void;
  stop: () => void;
  /** How much has been played, from 0 to 1. */
  progress: () => number;
  playing: boolean;
  failed: boolean;
}

// Loud enough to judge a sound, and most samples are louder. A player can only turn sounds down.
const TARGET_LOUDNESS = -18;
// About that of a usual sample, so that a sound without a measurement does not stand out.
const UNKNOWN_LOUDNESS = -12;

/** The volume, from 0 to 1, that makes loud sounds about as loud as the others. */
function evenVolume(loudness: number | null): number {
  const tooLoud = (loudness ?? UNKNOWN_LOUDNESS) - TARGET_LOUDNESS;
  return Math.min(1, 10 ** (-tooLoud / 20));
}

/** The speed at which a loop goes with the project. A loop at half or double its BPM goes too. */
function matchingSpeed({ sample_type, bpm }: Sample, projectBpm: number | null): number {
  if (sample_type !== "loop" || !bpm || projectBpm === null) return 1;
  const speed = projectBpm / bpm;
  return speed / 2 ** Math.round(Math.log2(speed));
}

function setSpeed(audio: HTMLAudioElement, speed: number) {
  // Loading a sound goes back to the default speed. The pitch stays the same at any speed.
  audio.defaultPlaybackRate = speed;
  audio.playbackRate = speed;
}

function applyPlayback(audio: HTMLAudioElement, sample: Sample, playback: Playback) {
  // Squared, because ears hear small differences better in quiet sounds than in loud ones.
  audio.volume = evenVolume(sample.loudness) * (playback.volume / 100) ** 2;
  audio.loop = playback.repeatLoops && sample.sample_type === "loop";
}

export function usePlayer(projectBpm: number | null): Player {
  const element = useRef<HTMLAudioElement>(null);
  const current = useRef<Sample>(null);
  const [playback] = usePlayback();
  const [playing, setPlaying] = useState(false);
  const [failed, setFailed] = useState(false);

  const stop = useCallback(() => {
    element.current?.pause();
  }, []);

  const play = useCallback(
    (sample: Sample, position = 0) => {
      const { id, duration_ms } = sample;
      current.current = sample;
      const audio = (element.current ??= new Audio());
      audio.onplay = () => {
        setPlaying(true);
      };
      // Also fires when the sound ends.
      audio.onpause = () => {
        setPlaying(false);
      };
      const url = audioUrl(id);
      setFailed(false);
      applyPlayback(audio, sample, playback);
      if (audio.getAttribute("src") !== url || audio.error) audio.src = url;
      // Also for 0: a sound that is still loading keeps the place that was set for the one before.
      audio.currentTime = (position * duration_ms) / 1000;
      setSpeed(audio, matchingSpeed(sample, projectBpm));
      audio.play().catch((reason: unknown) => {
        // Moving to the next sound interrupts this one, which is not a failure.
        const interrupted = reason instanceof DOMException && reason.name === "AbortError";
        if (interrupted) return;
        setPlaying(false);
        setFailed(true);
      });
    },
    [projectBpm, playback],
  );

  const progress = useCallback(() => {
    const audio = element.current;
    return audio && audio.duration > 0 ? audio.currentTime / audio.duration : 0;
  }, []);

  // A loop that is playing follows the BPM as it is typed or tapped.
  useEffect(() => {
    if (element.current && current.current) {
      setSpeed(element.current, matchingSpeed(current.current, projectBpm));
    }
  }, [projectBpm]);

  // The settings may be changed in the full window while the small one plays.
  useEffect(() => {
    if (element.current && current.current) {
      applyPlayback(element.current, current.current, playback);
    }
  }, [playback]);

  useEffect(() => stop, [stop]);

  useEffect(() => {
    if (!isTauri()) return;
    // A hidden window would go on playing, out of reach of the keyboard.
    const listening = getCurrentWindow().listen("hidden", stop);
    return () => {
      void listening.then((stopListening) => {
        stopListening();
      });
    };
  }, [stop]);

  return { play, stop, progress, playing, failed };
}
