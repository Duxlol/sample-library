"""Measures how loud a sound is and how much silence surrounds it."""

import math

import numpy as np
import pyloudnorm

from app.analysis.audio import Audio
from app.analysis.results import Levels

SILENCE_DB = -60
# The loudness standard measures in blocks of this length.
BLOCK_SECONDS = 0.4
MAX_LOUDNESS_CHANNELS = 5


def measure_levels(audio: Audio) -> Levels:
    volume = np.abs(audio.channels).max(axis=1)
    peak = float(volume.max())
    if peak == 0:
        return Levels(None, None, None, None)
    # Silence is judged against the sound's own peak, so quiet recordings are not all silence.
    audible = np.flatnonzero(volume > peak * 10 ** (SILENCE_DB / 20))
    after = len(volume) - 1 - int(audible[-1])
    return Levels(
        peak_db=20 * math.log10(peak),
        loudness=_loudness(audio),
        leading_silence_ms=round(int(audible[0]) * 1000 / audio.rate),
        trailing_silence_ms=round(after * 1000 / audio.rate) if audio.is_complete else None,
    )


def _loudness(audio: Audio) -> float | None:
    """Loudness in LUFS. A sound shorter than one block is measured as a single short block."""
    channels = audio.channels
    if channels.shape[1] > MAX_LOUDNESS_CHANNELS:
        channels = audio.mono[:, np.newaxis]
    # Just under the full length, because rounding could make the block longer than the sound.
    block_seconds = min(BLOCK_SECONDS, audio.seconds * (1 - 1e-9))
    meter = pyloudnorm.Meter(audio.rate, block_size=block_seconds)
    loudness = float(meter.integrated_loudness(channels))
    # Sounds below the standard's -70 LUFS floor come back as minus infinity.
    return loudness if math.isfinite(loudness) else None
