"""Frees memory that is only needed now and then."""

import threading
from collections.abc import Callable

IDLE_SECONDS = 300


class IdleTimer:
    """Calls `free` once nothing was used for a while. `free` runs in a thread of its own."""

    def __init__(self, free: Callable[[], None]) -> None:
        self._free = free
        self._timer: threading.Timer | None = None

    def restart(self) -> None:
        if self._timer:
            self._timer.cancel()
        self._timer = threading.Timer(IDLE_SECONDS, self._free)
        # The app must be able to close before then.
        self._timer.daemon = True
        self._timer.start()
