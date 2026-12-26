"""Turns a description such as "dusty vinyl snare" into a vector to compare sounds with."""

import importlib.util
import threading
from pathlib import Path
from typing import TYPE_CHECKING

from app.analysis.classify import Vectors
from app.analysis.model_files import CLAP_FILES
from app.search.idle import IdleTimer

if TYPE_CHECKING:
    from app.analysis.clap import ClapTextModel

REMEMBERED_DESCRIPTIONS = 200


class ModelMissingError(Exception):
    """The AI model or the packages that run it are not on this computer yet."""


class DescriptionReader:
    """Loads the AI model for the first description, and frees it again when it is not used.

    It takes about 500 MB, and most sessions may never need it.
    """

    def __init__(self, model_folder: Path) -> None:
        self._folder = model_folder
        self._lock = threading.Lock()
        self._model: ClapTextModel | None = None
        self._remembered: dict[str, Vectors] = {}
        self._idle = IdleTimer(self._free)

    def read(self, description: str) -> Vectors:
        with self._lock:
            if description not in self._remembered:
                vector = self._load().embed_texts([description])[0]
                if len(self._remembered) == REMEMBERED_DESCRIPTIONS:
                    del self._remembered[next(iter(self._remembered))]
                self._remembered[description] = vector
                self._idle.restart()
            return self._remembered[description]

    def _free(self) -> None:
        with self._lock:
            self._model = None

    def _load(self) -> "ClapTextModel":
        if self._model is None:
            has_packages = all(
                importlib.util.find_spec(name) for name in ("onnxruntime", "tokenizers")
            )
            if not has_packages or not all(
                (self._folder / file.name).exists() for file in CLAP_FILES
            ):
                raise ModelMissingError
            from app.analysis.clap import ClapTextModel

            self._model = ClapTextModel(self._folder)
        return self._model
