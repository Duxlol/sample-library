import logging
import sqlite3
import threading
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

from app.db.database import connect
from app.ingest.local_folder import run_import, start_import

logger = logging.getLogger(__name__)


class ImportBusyError(Exception):
    """Another import is still running."""


class ImportRunner:
    """Runs one import at a time in the background, so the app stays usable."""

    def __init__(self, database_path: Path, on_end: Callable[[], None]) -> None:
        self._database_path = database_path
        self._on_end = on_end
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._import_id: int | None = None

    def start(self, folder: Path) -> int:
        with self._lock:
            if self._thread and self._thread.is_alive():
                raise ImportBusyError
            with closing(connect(self._database_path)) as connection:
                import_id = start_import(connection, folder)
            self._stop.clear()
            self._import_id = import_id
            self._thread = threading.Thread(target=self._run, args=(import_id,))
            self._thread.start()
            return import_id

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def stop(self, import_id: int) -> None:
        with self._lock:
            if import_id == self._import_id:
                self._stop.set()

    def resume_interrupted(self) -> None:
        """Continue the import that was running when the app last closed."""
        with closing(connect(self._database_path)) as connection:
            row = connection.execute(
                "SELECT folder FROM imports WHERE status = 'running'"
            ).fetchone()
        if row:
            self.start(Path(row["folder"]))

    def close(self) -> None:
        """Pause the running import. It stays marked as running, so the next start continues it."""
        with self._lock:
            if self._thread is None or not self._thread.is_alive() or self._stop.is_set():
                return
            self._stop.set()
            self._thread.join()
            with closing(connect(self._database_path)) as connection, connection:
                connection.execute(
                    "UPDATE imports SET status = 'running' WHERE id = ? AND status = 'stopped'",
                    (self._import_id,),
                )

    def _run(self, import_id: int) -> None:
        with closing(connect(self._database_path)) as connection:
            try:
                run_import(connection, import_id, self._stop.is_set)
            except (OSError, sqlite3.Error) as error:
                # Nothing above this thread can report the problem, for example a full disk.
                logger.exception("Import %s failed", import_id)
                with connection:
                    connection.execute(
                        "UPDATE imports SET status = 'failed', error = ? WHERE id = ?",
                        (str(error), import_id),
                    )
        self._on_end()
