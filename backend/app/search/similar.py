"""Ranks sounds by how alike they are to the AI model."""

import sqlite3
import threading
from typing import NamedTuple

import numpy as np

from app.analysis.classify import Vectors
from app.analysis.model_files import MODEL_ID
from app.search.filters import SOUNDS, Filters, matching
from app.search.idle import IdleTimer

VECTOR_LENGTH = 512


class Ranking(NamedTuple):
    sample_ids: list[int]
    """The closest first."""
    not_analyzed: int
    """Sounds that pass the filters but could not be compared yet."""


class SoundVectors:
    """Every sound's vector, kept in memory while it is used.

    For 80,000 sounds that takes about 160 MB.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._idle = IdleTimer(self._free)
        self._free()

    def vector_of(self, connection: sqlite3.Connection, sample_id: int) -> Vectors | None:
        ids, vectors = self._current(connection)
        position = np.searchsorted(ids, sample_id)
        if position == len(ids) or ids[position] != sample_id:
            return None
        vector: Vectors = vectors[position]
        return vector

    def rank(self, connection: sqlite3.Connection, target: Vectors, filters: Filters) -> Ranking:
        """Rank the sounds that pass the filters, so a narrow search still finds enough."""
        ids, vectors = self._current(connection)
        condition, values = matching(filters)
        rows = connection.execute(
            f"SELECT samples.id FROM {SOUNDS} WHERE {condition}",  # noqa: S608
            values,
        )
        wanted = np.fromiter((row[0] for row in rows), dtype=np.int64)
        can_rank = np.isin(ids, wanted, assume_unique=True)
        # The vectors have length 1, so this is their closeness.
        closeness = (vectors @ target)[can_rank]
        order = np.argsort(-closeness, kind="stable")
        return Ranking(ids[can_rank][order].tolist(), len(wanted) - int(can_rank.sum()))

    def _free(self) -> None:
        with self._lock:
            self._version: tuple[int, int] | None = None
            self._ids = np.empty(0, dtype=np.int64)
            self._vectors: Vectors = np.empty((0, VECTOR_LENGTH), dtype=np.float32)

    def _current(self, connection: sqlite3.Connection) -> tuple[np.ndarray, Vectors]:
        """Load the vectors again if any were added, replaced or deleted."""
        with self._lock:
            # A replaced row gets a new, higher rowid.
            version = tuple(
                connection.execute(
                    "SELECT count(*), coalesce(max(rowid), 0) FROM embeddings"
                ).fetchone()
            )
            if version != self._version:
                rows = connection.execute(
                    "SELECT sample_id, vector FROM embeddings WHERE model_id = ?"
                    " ORDER BY sample_id",
                    (MODEL_ID,),
                )
                ids: list[int] = []
                # Row by row, because all rows at once would take the memory twice.
                vectors = bytearray()
                for row in rows:
                    ids.append(row["sample_id"])
                    vectors += row["vector"]
                self._ids = np.array(ids, dtype=np.int64)
                self._vectors = np.frombuffer(vectors, dtype="<f4").reshape(-1, VECTOR_LENGTH)
                self._version = version
            self._idle.restart()
            return self._ids, self._vectors
