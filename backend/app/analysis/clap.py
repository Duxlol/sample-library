"""Runs the CLAP model, which places sounds and descriptions in one space so they can be compared.

Needs the optional `models` packages. The model files are a conversion of
laion/clap-htsat-unfused (Apache-2.0) that runs without PyTorch.
"""

from collections.abc import Sequence
from pathlib import Path

import librosa
import numpy as np
import onnxruntime
from tokenizers import Tokenizer

from app.analysis.audio import Audio
from app.analysis.classify import Vectors

# These settings are part of the model: it was trained on audio prepared exactly this way.
RATE = 48_000
CLIP_SAMPLES = 10 * RATE
FFT_SIZE = 1024
HOP = 480
MEL_BANDS = 64
MIN_FREQUENCY = 50
MAX_FREQUENCY = 14_000
MAX_WORDS = 77


class ClapAudioModel:
    """Load it once and reuse it, because loading takes far longer than one sound."""

    def __init__(self, folder: Path, threads: int = 0) -> None:
        """`threads` is for one sound. 0 uses every processor core, which wastes time when
        several sounds are analyzed at once.
        """
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        self._session = onnxruntime.InferenceSession(folder / "audio_model.onnx", options)

    def embed_audio(self, audio: Audio) -> Vectors:
        """One vector of length 1 for the sound's first 10 seconds."""
        features = prepare_audio(audio)[np.newaxis, np.newaxis]
        vectors = self._session.run(["audio_embeds"], {"input_features": features})[0]
        return _normalize(vectors[0])


class ClapTextModel:
    """Four times the size of the audio part, and most sounds are analyzed without it."""

    def __init__(self, folder: Path) -> None:
        self._session = onnxruntime.InferenceSession(folder / "text_model.onnx")
        self._tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._tokenizer.enable_truncation(MAX_WORDS)

    def embed_texts(self, texts: Sequence[str]) -> Vectors:
        """One vector of length 1 per text, comparable with the ones for sounds."""
        # The converted model cannot tell padding from words, so texts of different lengths
        # cannot share a batch.
        encoded = [self._tokenizer.encode(text).ids for text in texts]
        vectors = [
            self._session.run(["text_embeds"], {"input_ids": np.array([ids], dtype=np.int64)})[0][0]
            for ids in encoded
        ]
        return _normalize(np.stack(vectors))


def prepare_audio(audio: Audio) -> Vectors:
    """The picture of the sound that the model looks at: loudness per moment and pitch band."""
    # A second more than needed, so that the resampler's edge falls outside the clip.
    seconds = CLIP_SAMPLES // RATE + 1
    mono = audio.mono[: seconds * audio.rate]
    mono = librosa.resample(mono, orig_sr=audio.rate, target_sr=RATE)[:CLIP_SAMPLES]
    # Short sounds are repeated as often as they fit whole, then padded with silence.
    mono = np.tile(mono, CLIP_SAMPLES // len(mono))
    mono = np.pad(mono, (0, CLIP_SAMPLES - len(mono)))
    bands = librosa.feature.melspectrogram(
        y=mono,
        sr=RATE,
        n_fft=FFT_SIZE,
        hop_length=HOP,
        n_mels=MEL_BANDS,
        fmin=MIN_FREQUENCY,
        fmax=MAX_FREQUENCY,
        pad_mode="reflect",
    )
    picture: Vectors = librosa.power_to_db(bands, top_db=None).T.astype(np.float32)
    return picture


def _normalize(vectors: Vectors) -> Vectors:
    normalized: Vectors = vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)
    return normalized.astype(np.float32)
