"""Microsoft Outlook/365 Calendar integration via Microsoft Graph API."""

import logging
from datetime import datetime

import httpx
import msal

from src.calendar_sync.base import CalendarProvider, ExternalEvent
from src.config import settings

logger = logging.getLogger(__name__)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
SCOPES = ["Calendars.ReadWrite"]


class OutlookCalendarProvider(CalendarProvider):
    """Outlook Calendar sync using MSAL + Microsoft Graph."""

    def _get_msal_app(self) -> msal.ConfidentialClientApplication:
        return msal.ConfidentialClientApplication(
            settings.outlook_client_id,
            authority="https://login.microsoftonline.com/common",
            client_credential=settings.outlook_client_secret,
        )

    def _headers(self, auth: dict) -> dict:
        return {
            "Authorization": f"Bearer {auth['access_token']}",
            "Content-Type": "application/json",
        }

    async def authenticate(self, credentials: dict) -> dict:
        app = self._get_msal_app()

        if "code" in credentials:
            result = app.acquire_token_by_authorization_code(
                credentials["code"],
                scopes=SCOPES,
                redirect_uri=settings.outlook_redirect_uri,
            )
            if "access_token" in result:
                return {
                    "access_token": result["access_token"],
                    "refresh_token": result.get("refresh_token"),
                    "provider": "outlook",
                }
            raise ValueError(f"Auth failed: {result.get('error_description', 'Unknown error')}")

        auth_url = app.get_authorization_request_url(
            SCOPES, redirect_uri=settings.outlook_redirect_uri
        )
        return {"auth_url": auth_url, "provider": "outlook"}

    async def list_calendars(self, auth: dict) -> list[dict]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{GRAPH_BASE}/me/calendars", headers=self._headers(auth))
            resp.raise_for_status()
            data = resp.json()

        return [
            {
                "id": cal["id"],
                "name": cal.get("name", ""),
                "primary": cal.get("isDefaultCalendar", False),
            }
            for cal in data.get("value", [])
        ]

    async def fetch_events(
        self, auth: dict, calendar_id: str, start: datetime, end: datetime
    ) -> list[ExternalEvent]:
        params = {
            "startDateTime": start.isoformat() + "Z",
            "endDateTime": end.isoformat() + "Z",
            "$orderby": "start/dateTime",
            "$top": 250,
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GRAPH_BASE}/me/calendars/{calendar_id}/calendarView",
                headers=self._headers(auth),
                params=params,
            )
            resp.raise_for_status()
            data = resp.json()

        events = []
        for item in data.get("value", []):
            events.append(
                ExternalEvent(
                    external_id=item["id"],
                    title=item.get("subject", "(No title)"),
                    start_time=datetime.fromisoformat(item["start"]["dateTime"]),
                    end_time=datetime.fromisoformat(item["end"]["dateTime"]),
                    location=item.get("location", {}).get("displayName"),
                    description=item.get("bodyPreview"),
                    all_day=item.get("isAllDay", False),
                )
            )
        return events

    async def push_event(self, auth: dict, calendar_id: str, event: ExternalEvent) -> str:
        body = {
            "subject": event.title,
            "body": {"contentType": "text", "content": event.description or ""},
            "start": {"dateTime": event.start_time.isoformat(), "timeZone": "UTC"},
            "end": {"dateTime": event.end_time.isoformat(), "timeZone": "UTC"},
            "isAllDay": event.all_day,
        }
        if event.location:
            body["location"] = {"displayName": event.location}

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{GRAPH_BASE}/me/calendars/{calendar_id}/events",
                headers=self._headers(auth),
                json=body,
            )
            resp.raise_for_status()
            return resp.json()["id"]

    async def update_event(self, auth: dict, calendar_id: str, event: ExternalEvent) -> None:
        body = {
            "subject": event.title,
            "body": {"contentType": "text", "content": event.description or ""},
            "start": {"dateTime": event.start_time.isoformat(), "timeZone": "UTC"},
            "end": {"dateTime": event.end_time.isoformat(), "timeZone": "UTC"},
        }
        if event.location:
            body["location"] = {"displayName": event.location}

        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{GRAPH_BASE}/me/events/{event.external_id}",
                headers=self._headers(auth),
                json=body,
            )
            resp.raise_for_status()

    async def delete_event(self, auth: dict, calendar_id: str, external_id: str) -> None:
        async with httpx.AsyncClient() as client:
            resp = await client.delete(
                f"{GRAPH_BASE}/me/events/{external_id}",
                headers=self._headers(auth),
            )
            resp.raise_for_status()
