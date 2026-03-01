"""CalDAV integration for Apple Calendar, Nextcloud, Radicale, etc."""

import logging
from datetime import datetime

import caldav

from src.calendar_sync.base import CalendarProvider, ExternalEvent

logger = logging.getLogger(__name__)


class CalDAVProvider(CalendarProvider):
    """CalDAV calendar sync — works with Apple iCloud, Nextcloud, Radicale, etc."""

    def _get_client(self, auth: dict) -> caldav.DAVClient:
        return caldav.DAVClient(
            url=auth["url"],
            username=auth.get("username"),
            password=auth.get("password"),
        )

    async def authenticate(self, credentials: dict) -> dict:
        """Validate CalDAV credentials by attempting to connect."""
        client = caldav.DAVClient(
            url=credentials["url"],
            username=credentials.get("username"),
            password=credentials.get("password"),
        )
        # Test connection
        principal = client.principal()
        _ = principal.calendars()
        return {
            "url": credentials["url"],
            "username": credentials.get("username"),
            "password": credentials.get("password"),
            "provider": "caldav",
        }

    async def list_calendars(self, auth: dict) -> list[dict]:
        client = self._get_client(auth)
        principal = client.principal()
        calendars = principal.calendars()
        return [
            {"id": str(cal.url), "name": cal.name or str(cal.url), "primary": i == 0}
            for i, cal in enumerate(calendars)
        ]

    async def fetch_events(
        self, auth: dict, calendar_id: str, start: datetime, end: datetime
    ) -> list[ExternalEvent]:
        client = self._get_client(auth)
        calendar = caldav.Calendar(client=client, url=calendar_id)
        results = calendar.date_search(start=start, end=end, expand=True)

        events = []
        for cal_event in results:
            vevents = cal_event.vobject_instance.vevent_list if hasattr(cal_event.vobject_instance, "vevent_list") else [cal_event.vobject_instance.vevent]
            for vevent in vevents:
                events.append(
                    ExternalEvent(
                        external_id=str(vevent.uid.value) if hasattr(vevent, "uid") else str(cal_event.url),
                        title=str(vevent.summary.value) if hasattr(vevent, "summary") else "(No title)",
                        start_time=vevent.dtstart.value if hasattr(vevent, "dtstart") else start,
                        end_time=vevent.dtend.value if hasattr(vevent, "dtend") else end,
                        location=str(vevent.location.value) if hasattr(vevent, "location") else None,
                        description=str(vevent.description.value) if hasattr(vevent, "description") else None,
                    )
                )
        return events

    async def push_event(self, auth: dict, calendar_id: str, event: ExternalEvent) -> str:
        client = self._get_client(auth)
        calendar = caldav.Calendar(client=client, url=calendar_id)

        vcal = f"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Family Calendar//EN
BEGIN:VEVENT
DTSTART:{event.start_time.strftime('%Y%m%dT%H%M%SZ')}
DTEND:{event.end_time.strftime('%Y%m%dT%H%M%SZ')}
SUMMARY:{event.title}
LOCATION:{event.location or ''}
DESCRIPTION:{event.description or ''}
END:VEVENT
END:VCALENDAR"""

        new_event = calendar.save_event(vcal)
        return str(new_event.url)

    async def update_event(self, auth: dict, calendar_id: str, event: ExternalEvent) -> None:
        client = self._get_client(auth)
        calendar = caldav.Calendar(client=client, url=calendar_id)
        try:
            existing = calendar.event_by_uid(event.external_id)
            existing.vobject_instance.vevent.summary.value = event.title
            existing.vobject_instance.vevent.dtstart.value = event.start_time
            existing.vobject_instance.vevent.dtend.value = event.end_time
            if hasattr(existing.vobject_instance.vevent, "location"):
                existing.vobject_instance.vevent.location.value = event.location or ""
            existing.save()
        except Exception:
            logger.exception("Failed to update CalDAV event %s", event.external_id)
            raise

    async def delete_event(self, auth: dict, calendar_id: str, external_id: str) -> None:
        client = self._get_client(auth)
        calendar = caldav.Calendar(client=client, url=calendar_id)
        try:
            existing = calendar.event_by_uid(external_id)
            existing.delete()
        except Exception:
            logger.exception("Failed to delete CalDAV event %s", external_id)
            raise
