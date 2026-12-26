import logging
import sqlite3
import threading
import time
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

from watchfiles import Change, watch

from app.db.database import connect
from app.ingest.audio_file import AUDIO_SUFFIXES
from app.ingest.local_folder import Stamp, import_changes
from app.ingest.runner import ImportRunner

# The start of the app comes first. Looking through a large library keeps the disk busy.
FIRST_LOOK_SECONDS = 20
# How often new and unplugged folders are noticed.
CHECK_FOLDERS_SECONDS = 10
SETTLE_SECONDS = 2
# Until files that are still being copied are tried again. It doubles each time.
RETRY_SECONDS = 10
LONGEST_REST_SECONDS = 30
# For changes that the system does not report, such as on some network drives.
FULL_LOOK_SECONDS = 3600
UNWATCHED_LOOK_SECONDS = 180

logger = logging.getLogger(__name__)


class FolderWatch:
    """Brings the library up to date when files in the imported folders change.

    The system reports changes as they happen. Changes from before the start are found by looking
    through the folders once. It gives way to an import that the user starts. Folders whose import
    was stopped or failed are left alone until the user updates them.
    """

    def __init__(
        self, database_path: Path, importer: ImportRunner, on_new_sounds: Callable[[], None]
    ) -> None:
        self._database_path = database_path
        self._importer = importer
        self._on_new_sounds = on_new_sounds
        self._closed = threading.Event()
        self._tried: dict[Path, Stamp] = {}
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._closed.set()
        # Listing a slow drive cannot be interrupted, and must not keep the app open.
        self._thread.join(timeout=2)

    def look(self, folders: dict[int, Path]) -> set[int]:
        """Import what changed, and return the folders that need another look soon."""
        unfinished: set[int] = set()
        with closing(connect(self._database_path)) as connection:
            for import_id in folders:
                if self._should_stop():
                    unfinished.add(import_id)
                    continue
                changes = import_changes(
                    connection,
                    import_id,
                    self._tried,
                    settle=lambda: self._closed.wait(SETTLE_SECONDS),
                    should_stop=self._should_stop,
                )
                if changes.has_new_sounds:
                    self._on_new_sounds()
                if changes.is_unfinished:
                    unfinished.add(import_id)
        return unfinished

    def folders(self) -> dict[int, Path]:
        with closing(connect(self._database_path)) as connection:
            rows = connection.execute("SELECT id, folder FROM imports WHERE status = 'finished'")
            folders = {row["id"]: Path(row["folder"]) for row in rows}
        # The folder may be on a drive that is not plugged in.
        return {import_id: folder for import_id, folder in folders.items() if folder.is_dir()}

    def _should_stop(self) -> bool:
        return self._closed.is_set() or self._importer.is_running()

    def _run(self) -> None:
        pause = FIRST_LOOK_SECONDS
        while not self._closed.wait(pause):
            pause = 0
            try:
                folders = self.folders()
                try:
                    self._watch(folders)
                except (OSError, RuntimeError):
                    # watchfiles raises RuntimeError for a drive that cannot report changes.
                    logger.exception("Could not watch the folders")
                    pause = UNWATCHED_LOOK_SECONDS
                    self.look(folders)
            except (OSError, sqlite3.Error):
                # Such as a full disk. The next look tries again.
                logger.exception("Could not look for new sounds")
                pause = UNWATCHED_LOOK_SECONDS

    def _watch(self, folders: dict[int, Path]) -> None:
        """Look through these folders, and again at each change, until there are other folders."""
        waiting = set(folders)
        due = time.monotonic()
        next_full_look = due + FULL_LOOK_SECONDS
        retry = RETRY_SECONDS
        for changes in watch(
            *folders.values(),
            watch_filter=_may_matter,
            step=500,
            rust_timeout=int(CHECK_FOLDERS_SECONDS * 1000),
            yield_on_timeout=True,
            stop_event=self._closed,
        ):
            started = time.monotonic()
            if started >= next_full_look:
                waiting = set(folders)
                due = started
                next_full_look = started + FULL_LOOK_SECONDS
            if changes:
                waiting |= {
                    import_id
                    for import_id, folder in folders.items()
                    if any(Path(path).is_relative_to(folder) for _, path in changes)
                }
                due = started
                retry = RETRY_SECONDS
            if waiting and started >= due:
                waiting = self.look({import_id: folders[import_id] for import_id in waiting})
                # A folder that changes all the time must not keep the disk busy.
                took = time.monotonic() - started
                if self._closed.wait(min(2 * took, LONGEST_REST_SECONDS)):
                    return
                due = time.monotonic() + retry
                retry = min(2 * retry, UNWATCHED_LOOK_SECONDS)
            if self.folders() != folders:
                return


def _may_matter(change: Change, path: str) -> bool:
    if Path(path).suffix.lower() in AUDIO_SUFFIXES:
        return True
    # A whole folder that comes or goes is reported as one change, and what is gone could have
    # been a folder. Folders also change whenever something in them does, which says nothing new.
    return change == Change.deleted or (change == Change.added and Path(path).is_dir())
