"""Analyzes every waiting sound, in a process of its own. Started by AnalysisRunner.

Each line it prints is a report for the app. If the app is gone, printing fails and this ends too.
"""

import json
import logging
import os
import sqlite3
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
from pathlib import Path
from urllib.error import URLError

from app.analysis.analyze import Tagger, analyze_sound, tag_again
from app.analysis.audio import Audio
from app.analysis.classify import Classifier, Guess, Vectors
from app.analysis.model_files import CLAP_FILES, download_model
from app.analysis.results import Analysis, Tags
from app.db.analysis import (
    find_earlier_analysis,
    imported_folder,
    next_waiting,
    save_analysis,
    save_failure,
    save_tags,
    source_tags,
)
from app.db.database import connect
from app.db.samples import find_file

BATCH_SIZE = 50
# Each one may hold five minutes of audio in memory, so more processor cores do not add more.
SOUNDS_AT_ONCE = min(os.cpu_count() or 1, 6)

Classify = Callable[[Vectors], Guess]

logger = logging.getLogger(__name__)


class NoConnectionError(Exception):
    pass


def main(database: Path, models: Path) -> None:
    try:
        download_model(
            models, CLAP_FILES, lambda done, total: _report(downloaded=done, total=total)
        )
    except (URLError, ConnectionError, TimeoutError) as error:
        raise NoConnectionError(
            "The AI model could not be downloaded. Check your internet connection."
        ) from error
    with closing(connect(database)) as connection:
        analyze_waiting(connection, *_load_tagger(models))


def analyze_waiting(connection: sqlite3.Connection, tag: Tagger, classify: Classify) -> None:
    pool = ThreadPoolExecutor(SOUNDS_AT_ONCE)
    try:
        last_id = 0
        while batch := next_waiting(connection, last_id, BATCH_SIZE):
            results = _analyze_batch(connection, batch, tag, classify, pool)
            # Saved together after the slow part, so the database is never locked for long.
            with connection:
                for sample_id, result in results.items():
                    if isinstance(result, Analysis):
                        save_analysis(connection, sample_id, result)
                    elif isinstance(result, Tags):
                        save_tags(connection, sample_id, result)
                    else:
                        save_failure(connection, sample_id, result)
            last_id = batch[-1]
    finally:
        # Without this, the rest of the batch would still be analyzed after the app is gone.
        pool.shutdown(cancel_futures=True)


def _analyze_batch(
    connection: sqlite3.Connection,
    batch: list[int],
    tag: Tagger,
    classify: Classify,
    pool: ThreadPoolExecutor,
) -> dict[int, Analysis | Tags | str]:
    """Return each sound's result or what went wrong. Leaves out sounds whose file is not there."""
    results: dict[int, Analysis | Tags | str] = {}
    jobs = {}
    for sample_id in batch:
        # The database is only used here, because a connection cannot serve several threads.
        if found := find_file(connection, sample_id):
            path, _ = found
            folder = imported_folder(connection, path)
            tags = source_tags(connection, sample_id)
            if earlier := find_earlier_analysis(connection, sample_id):
                guess = classify(earlier.vector)
                if new_tags := tag_again(path, folder, tags, guess, earlier.tags):
                    results[sample_id] = new_tags
                    continue
            jobs[pool.submit(_analyze, path, folder, tags, tag)] = sample_id
    for job in as_completed(jobs):
        _report()
        result = job.result()
        if result is not None:
            results[jobs[job]] = result
    return results


def _analyze(path: Path, folder: Path, tags: Sequence[str], tag: Tagger) -> Analysis | str | None:
    try:
        return analyze_sound(path, folder, tags, tag)
    except Exception as error:
        if not path.is_file():
            return None  # Its drive was unplugged after the batch began.
        # Audio files break in endless ways, and one of them must not stop all the others.
        logger.exception("Could not analyze %s", path)
        return str(error) or type(error).__name__


def _load_tagger(models: Path) -> tuple[Tagger, Classify]:
    # The rest of this file has to work without the optional model packages.
    from app.analysis.clap import ClapAudioModel, ClapTextModel

    # The part that reads text is large and only needed here, so its memory is freed right away.
    classifier = Classifier(ClapTextModel(models).embed_texts)
    model = ClapAudioModel(models, threads=1)

    def tag(audio: Audio) -> tuple[Vectors, Guess]:
        vector = model.embed_audio(audio)
        return vector, classifier.classify(vector)

    return tag, classifier.classify


def _report(**values: int | str) -> None:
    print(json.dumps(values), flush=True)


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]), Path(sys.argv[2]))
    except Exception as error:
        logger.exception("The analysis stopped")
        _report(error=str(error) or type(error).__name__)
        sys.exit(1)
