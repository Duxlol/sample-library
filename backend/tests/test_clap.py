"""Checks the real model. Downloads 620 MB into data/models the first time."""

from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pytest

from app.analysis.audio import Audio
from app.analysis.model_files import CLAP_FILES, download_model
from app.settings import database_path

if TYPE_CHECKING:
    from app.analysis.clap import ClapAudioModel, ClapTextModel

pytestmark = pytest.mark.local
RATE = 44_100


@pytest.fixture(scope="module")
def folder() -> Path:
    folder = database_path().parent / "models"
    download_model(folder, CLAP_FILES, lambda done, total: None)
    return folder


# CI leaves these packages out, so importing them at the top would fail there.
@pytest.fixture(scope="module")
def for_audio(folder: Path) -> "ClapAudioModel":
    from app.analysis.clap import ClapAudioModel

    return ClapAudioModel(folder)


@pytest.fixture(scope="module")
def for_texts(folder: Path) -> "ClapTextModel":
    from app.analysis.clap import ClapTextModel

    return ClapTextModel(folder)


def tone(frequency: float, seconds: float) -> Audio:
    time = np.arange(round(RATE * seconds)) / RATE
    samples = np.sin(2 * np.pi * frequency * time).astype(np.float32)
    return Audio(samples[:, None], RATE, is_complete=True)


@pytest.mark.parametrize("seconds", [0.01, 1, 10, 12])
def test_sounds_of_any_length_get_a_vector(for_audio: "ClapAudioModel", seconds: float) -> None:
    vector = for_audio.embed_audio(tone(440, seconds))
    assert vector.shape == (512,)
    assert vector.dtype == np.float32
    assert np.linalg.norm(vector) == pytest.approx(1, abs=1e-5)


def test_a_sound_is_closest_to_its_own_description(
    for_audio: "ClapAudioModel", for_texts: "ClapTextModel"
) -> None:
    texts = for_texts.embed_texts(["a deep sub bass", "a person speaking", "a hi-hat"])
    closeness = texts @ for_audio.embed_audio(tone(50, 2))
    assert closeness.argmax() == 0


def test_a_text_gets_the_same_vector_in_any_company(for_texts: "ClapTextModel") -> None:
    alone = for_texts.embed_texts(["a kick drum"])[0]
    together = for_texts.embed_texts(["a much longer description of a sound", "a kick drum"])[1]
    assert np.allclose(alone, together)
