"""Abstract base for calendar sync providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass
class ExternalEvent:
    """Normalized event from an external calendar."""
    external_id: str
    title: str
    start_time: datetime
    end_time: datetime
    location: str | None = None
    description: str | None = None
    all_day: bool = False
    recurrence_rule: str | None = None


class CalendarProvider(ABC):
    """Base class for calendar sync providers."""

    @abstractmethod
    async def authenticate(self, credentials: dict) -> dict:
        """Start OAuth flow or validate credentials. Returns auth tokens/state."""
        ...

    @abstractmethod
    async def list_calendars(self, auth: dict) -> list[dict]:
        """List available calendars for the authenticated user."""
        ...

    @abstractmethod
    async def fetch_events(
        self, auth: dict, calendar_id: str, start: datetime, end: datetime
    ) -> list[ExternalEvent]:
        """Fetch events from a specific calendar in a time range."""
        ...

    @abstractmethod
    async def push_event(self, auth: dict, calendar_id: str, event: ExternalEvent) -> str:
        """Create an event in the external calendar. Returns external event ID."""
        ...

    @abstractmethod
    async def update_event(self, auth: dict, calendar_id: str, event: ExternalEvent) -> None:
        """Update an existing event in the external calendar."""
        ...

    @abstractmethod
    async def delete_event(self, auth: dict, calendar_id: str, external_id: str) -> None:
        """Delete an event from the external calendar."""
        ...
