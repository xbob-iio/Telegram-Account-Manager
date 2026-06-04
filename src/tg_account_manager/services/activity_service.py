from __future__ import annotations

from ..models import LogLevel
from ..storage.database import Repository


class ActivityController:
    """Stores and reports safe monitoring state without performing bulk user actions."""

    def __init__(self, repository: Repository) -> None:
        self.repository = repository
        self._state = "stopped"

    @property
    def state(self) -> str:
        return self._state

    def start(self) -> str:
        self._state = "running"
        self.repository.set_setting("activity_state", self._state)
        self.repository.add_log(LogLevel.INFO, "activity", "Monitoring started")
        return self._state

    def pause(self) -> str:
        self._state = "paused"
        self.repository.set_setting("activity_state", self._state)
        self.repository.add_log(LogLevel.INFO, "activity", "Monitoring paused")
        return self._state

    def stop(self) -> str:
        self._state = "stopped"
        self.repository.set_setting("activity_state", self._state)
        self.repository.add_log(LogLevel.INFO, "activity", "Monitoring stopped")
        return self._state

    def restart(self) -> str:
        self.stop()
        return self.start()
