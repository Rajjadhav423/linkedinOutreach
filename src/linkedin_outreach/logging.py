from __future__ import annotations

import logging


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


class BraceLogger:
    def __init__(self, name: str) -> None:
        self._logger = logging.getLogger(name)

    def info(self, message: str, *args: object) -> None:
        self._logger.info(message.format(*args))

    def warning(self, message: str, *args: object) -> None:
        self._logger.warning(message.format(*args))

    def error(self, message: str, *args: object) -> None:
        self._logger.error(message.format(*args))

    def exception(self, message: str, *args: object) -> None:
        self._logger.exception(message.format(*args))


logger = BraceLogger("linkedin_outreach")
