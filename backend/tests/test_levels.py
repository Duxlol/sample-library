from pathlib import Path

import numpy as np
import pytest
import soundfile

from app.analysis import audio as audio_module
from app.analysis.audio import Audio, load_audio
from app.analysis.levels import measure_levels
from app.analysis.results import Levels
from app.ingest.audio_file import UnreadableAudioError

RATE = 48_000


def tone(seconds: float, volume: float = 1.0, channels: int = 1) -> Audio:
    time = np.arange(round(RATE * seconds)) / RATE
    wave = volume * np.sin(2 * np.pi * 997 * time)
    return Audio(np.tile(wave[:, None], channels).astype(np.float32), RATE, is_complete=True)


def silence(seconds: float) -> np.ndarray:
    return np.zeros((round(RATE * seconds), 1), dtype=np.float32)


# The loudness standard defines a full-scale 997 Hz tone in one channel as -3.01 LUFS.
@pytest.mark.parametrize("seconds", [3, 0.4, 0.05])
def test_loudness_of_the_reference_tone(seconds: float) -> None:
    levels = measure_levels(tone(seconds))
    assert levels.loudness == pytest.approx(-3.01, abs=0.3)
    assert levels.peak_db == pytest.approx(0, abs=0.01)


def test_half_the_volume_is_six_decibels_less() -> None:
    levels = measure_levels(tone(1, volume=0.5))
    assert levels.peak_db == pytest.approx(-6.02, abs=0.01)
    assert levels.loudness == pytest.approx(-9.03, abs=0.1)


@pytest.mark.parametrize("volume", [1, 0.01])
def test_silence_around_a_sound(volume: float) -> None:
    sound = tone(0.5, volume).channels
    audio = Audio(np.concatenate([silence(0.25), sound, silence(1)]), RATE, is_complete=True)
    levels = measure_levels(audio)
    assert levels.leading_silence_ms == pytest.approx(250, abs=1)
    assert levels.trailing_silence_ms == pytest.approx(1000, abs=1)


def test_silent_file_has_no_levels() -> None:
    assert measure_levels(Audio(silence(1), RATE, True)) == Levels(None, None, None, None)


def test_a_single_sample_and_many_channels_do_not_fail() -> None:
    assert measure_levels(Audio(np.ones((1, 1), np.float32), RATE, True)).peak_db == 0
    assert measure_levels(tone(1, channels=8)).loudness is not None


def test_long_files_are_read_in_part(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(audio_module, "MAX_SECONDS", 1)
    path = tmp_path / "long.wav"
    soundfile.write(path, tone(1.5).channels, RATE)
    audio = load_audio(path)
    assert (audio.seconds, audio.is_complete) == (1, False)
    assert measure_levels(audio).trailing_silence_ms is None


def test_broken_values_are_read_as_silence(tmp_path: Path) -> None:
    path = tmp_path / "broken.wav"
    samples = np.array([0.5, np.nan, np.inf, -0.5], dtype=np.float32)
    soundfile.write(path, samples, RATE, subtype="FLOAT")
    assert load_audio(path).channels[:, 0].tolist() == [0.5, 0, 0, -0.5]


@pytest.mark.parametrize("content", [b"", b"not audio"])
def test_damaged_file_is_reported(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "damaged.wav"
    path.write_bytes(content)
    with pytest.raises(UnreadableAudioError):
        load_audio(path)


def test_short_sounds_of_any_length_can_be_measured() -> None:
    # For some of these lengths, seconds times rate comes out just above the number of values.
    for length in range(4800, 4900):
        assert measure_levels(tone(length / RATE)).loudness is not None
