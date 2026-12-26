"""Logs how long the app takes to start, to find out what is slow on a real PC."""

import logging
import time

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("uvicorn.error")


class StartLog:
    """Passes everything on to the app, and logs when each step was reached for the first time."""

    def __init__(self, app: ASGIApp, started: float) -> None:
        """`started` is when the person opened the app, in seconds since 1970."""
        self._app = app
        self._started = started
        self._reached: set[str] = set()

    def reached(self, step: str) -> None:
        if step not in self._reached:
            self._reached.add(step)
            logger.info("Start: %s after %.2f seconds", step, time.time() - self._started)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def send_and_log(message: Message) -> None:
            await send(message)
            if message["type"] == "lifespan.startup.complete":
                self.reached("library opened")
            elif message["type"] == "http.response.body" and scope["path"] == "/api/samples":
                self.reached("first sounds sent")

        if scope["type"] == "http":
            self.reached("window asked for the library")
        await self._app(scope, receive, send_and_log)
