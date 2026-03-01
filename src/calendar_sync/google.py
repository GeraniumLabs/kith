"""Google Calendar integration via Google Calendar API v3."""

import logging
from datetime import datetime

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from src.calendar_sync.base import CalendarProvider, ExternalEvent
from src.config import settings

logger = logging.getLogger(__name__)


class GoogleCalendarProvider(CalendarProvider):
    """Google Calendar sync using OAuth2 + Calendar API."""

    def _build_service(self, auth: dict):
        creds = Credentials(
            token=auth["access_token"],
            refresh_token=auth.get("refresh_token"),
            token_uri="https://oauth2.googleapis.com/token",
            client_id=settings.google_client_id,
            client_secret=settings.google_client_secret,
        )
        return build("calendar", "v3", credentials=creds)

    async def authenticate(self, credentials: dict) -> dict:
        """Exchange authorization code for tokens."""
        from google_auth_oauthlib.flow import Flow

        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [settings.google_redirect_uri],
                }
            },
            scopes=["https://www.googleapis.com/auth/calendar"],
        )
        flow.redirect_uri = settings.google_redirect_uri

        if "code" in credentials:
            flow.fetch_token(code=credentials["code"])
            creds = flow.credentials
            return {
                "access_token": creds.token,
                "refresh_token": creds.refresh_token,
                "provider": "google",
            }

        # Generate auth URL
        auth_url, _ = flow.authorization_url(prompt="consent", access_type="offline")
        return {"auth_url": auth_url, "provider": "google"}

    async def list_calendars(self, auth: dict) -> list[dict]:
        service = self._build_service(auth)
        result = service.calendarList().list().execute()
        return [
            {"id": cal["id"], "name": cal.get("summary", ""), "primary": cal.get("primary", False)}
            for cal in result.get("items", [])
        ]

    async def fetch_events(
        self, auth: dict, calendar_id: str, start: datetime, end: datetime
    ) -> list[ExternalEvent]:
        service = self._build_service(auth)
        result = (
            service.events()
            .list(
                calendarId=calendar_id,
                timeMin=start.isoformat() + "Z",
                timeMax=end.isoformat() + "Z",
                singleEvents=True,
                orderBy="startTime",
                maxResults=250,
            )
            .execute()
        )

        events = []
        for item in result.get("items", []):
            start_dt = item["start"].get("dateTime") or item["start"].get("date")
            end_dt = item["end"].get("dateTime") or item["end"].get("date")
            all_day = "date" in item["start"]

            events.append(
                ExternalEvent(
                    external_id=item["id"],
                    title=item.get("summary", "(No title)"),
                    start_time=datetime.fromisoformat(start_dt.replace("Z", "+00:00")),
                    end_time=datetime.fromisoformat(end_dt.replace("Z", "+00:00")),
                    location=item.get("location"),
                    description=item.get("description"),
                    all_day=all_day,
                    recurrence_rule=item.get("recurrence", [None])[0] if item.get("recurrence") else None,
                )
            )
        return events

    async def push_event(self, auth: dict, calendar_id: str, event: ExternalEvent) -> str:
        service = self._build_service(auth)
        body = {
            "summary": event.title,
            "location": event.location,
            "description": event.description,
            "start": {"dateTime": event.start_time.isoformat(), "timeZone": "UTC"},
            "end": {"dateTime": event.end_time.isoformat(), "timeZone": "UTC"},
        }
        if event.recurrence_rule:
            body["recurrence"] = [f"RRULE:{event.recurrence_rule}"]

        result = service.events().insert(calendarId=calendar_id, body=body).execute()
        return result["id"]

    async def update_event(self, auth: dict, calendar_id: str, event: ExternalEvent) -> None:
        service = self._build_service(auth)
        body = {
            "summary": event.title,
            "location": event.location,
            "description": event.description,
            "start": {"dateTime": event.start_time.isoformat(), "timeZone": "UTC"},
            "end": {"dateTime": event.end_time.isoformat(), "timeZone": "UTC"},
        }
        service.events().update(
            calendarId=calendar_id, eventId=event.external_id, body=body
        ).execute()

    async def delete_event(self, auth: dict, calendar_id: str, external_id: str) -> None:
        service = self._build_service(auth)
        service.events().delete(calendarId=calendar_id, eventId=external_id).execute()
