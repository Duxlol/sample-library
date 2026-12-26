"""Finds the musical key of tonal sounds."""

import librosa
import numpy as np

from app.analysis.audio import Audio
from app.analysis.results import Key, Mode

RATE = 22050
# The key rarely changes within a loop, and this keeps long files quick.
MAX_SECONDS = 60
MIN_SECONDS = 0.5
# The lowest octave cannot be measured in less than this, so shorter sounds get silence added.
PADDED_SECONDS = 3

PITCHES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
# How well each pitch fits a key, from its root upwards, as rated by listeners
# (Krumhansl and Kessler, 1982).
PROFILES: dict[Mode, tuple[float, ...]] = {
    "major": (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88),
    "minor": (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17),
}

# Drums and noise fit no key well.
MIN_FIT = 0.7
# A single note or a bare melody fits several keys almost equally.
MIN_LEAD = 0.05


def find_key(audio: Audio) -> Key | None:
    """Compare the sound's pitches with what is typical for each key. Unclear keys stay empty."""
    if audio.seconds < MIN_SECONDS or not audio.channels.any():
        return None
    mono = audio.mono[: MAX_SECONDS * audio.rate]
    mono = librosa.resample(mono, orig_sr=audio.rate, target_sr=RATE)
    mono = np.pad(mono, (0, max(0, PADDED_SECONDS * RATE - len(mono))))
    pitches = librosa.feature.chroma_cqt(y=mono, sr=RATE, norm=None).sum(axis=1)
    if np.ptp(pitches) == 0:
        return None

    fits = [
        Key(root, mode, float(np.corrcoef(pitches, np.roll(profile, shift))[0, 1]))
        for mode, profile in PROFILES.items()
        for shift, root in enumerate(PITCHES)
    ]
    best, second = sorted(fits, key=lambda key: key.confidence, reverse=True)[:2]
    is_clear = best.confidence >= MIN_FIT and best.confidence - second.confidence >= MIN_LEAD
    return best if is_clear else None
