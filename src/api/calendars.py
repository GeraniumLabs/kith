"""Calendar integration API — OAuth flows, sync triggers, iCal import/export."""

import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.calendar_sync.base import ExternalEvent
from src.calendar_sync.google import GoogleCalendarProvider
from src.calendar_sync.ical import export_ics, parse_ics
from src.calendar_sync.outlook import OutlookCalendarProvider
from src.database import get_db
from src.models.event import Event
from src.models.family import FamilyMember

router = APIRouter(prefix="/api/calendars", tags=["calendars"])

_providers = {
    "google": GoogleCalendarProvider(),
    "outlook": OutlookCalendarProvider(),
}


# ── OAuth flows ───────────────────────────────────────────────────

@router.get("/{provider}/auth")
async def start_auth(provider: str):
    """Get OAuth authorization URL for a calendar provider."""
    if provider not in _providers:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")
    result = await _providers[provider].authenticate({})
    return result


@router.get("/{provider}/callback")
async def oauth_callback(provider: str, code: str):
    """Handle OAuth callback with authorization code."""
    if provider not in _providers:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")
    result = await _providers[provider].authenticate({"code": code})
    return result


# ── Sync ──────────────────────────────────────────────────────────

@router.post("/{provider}/sync")
async def sync_calendar(
    provider: str,
    member_id: str,
    calendar_id: str,
    access_token: str,
    refresh_token: str | None = None,
    days_ahead: int = 30,
    db: AsyncSession = Depends(get_db),
):
    """Pull events from an external calendar and merge into the local DB."""
    if provider not in _providers:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")

    member = await db.get(FamilyMember, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    auth = {"access_token": access_token, "refresh_token": refresh_token}
    now = datetime.utcnow()
    end = now + timedelta(days=days_ahead)

    external_events = await _providers[provider].fetch_events(auth, calendar_id, now, end)

    created = 0
    updated = 0
    for ext in external_events:
        # Check if event already exists
        existing = await db.execute(
            select(Event).where(
                and_(Event.external_id == ext.external_id, Event.source == provider)
            )
        )
        event = existing.scalars().first()

        if event:
            event.title = ext.title
            event.start_time = ext.start_time
            event.end_time = ext.end_time
            event.location = ext.location
            event.description = ext.description
            event.all_day = ext.all_day
            updated += 1
        else:
            event = Event(
                member_id=member_id,
                title=ext.title,
                start_time=ext.start_time,
                end_time=ext.end_time,
                location=ext.location,
                description=ext.description,
                all_day=ext.all_day,
                recurrence_rule=ext.recurrence_rule,
                source=provider,
                external_id=ext.external_id,
            )
            db.add(event)
            created += 1

    await db.commit()
    return {"created": created, "updated": updated, "total_fetched": len(external_events)}


# ── iCal import/export ────────────────────────────────────────────

@router.post("/import/ics")
async def import_ics(
    member_id: str,
    file: UploadFile,
    db: AsyncSession = Depends(get_db),
):
    """Import events from an .ics file."""
    member = await db.get(FamilyMember, member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    content = await file.read()
    external_events = parse_ics(content)

    created = 0
    for ext in external_events:
        event = Event(
            member_id=member_id,
            title=ext.title,
            start_time=ext.start_time,
            end_time=ext.end_time,
            location=ext.location,
            description=ext.description,
            all_day=ext.all_day,
            recurrence_rule=ext.recurrence_rule,
            source="ical_import",
            external_id=ext.external_id,
        )
        db.add(event)
        created += 1

    await db.commit()
    return {"imported": created}


@router.get("/export/ics")
async def export_ics_endpoint(
    family_id: str,
    member_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Export events as an .ics file."""
    members_q = select(FamilyMember.id).where(FamilyMember.family_id == family_id)
    if member_id:
        members_q = members_q.where(FamilyMember.id == member_id)
    members_result = await db.execute(members_q)
    member_ids = [row[0] for row in members_result.all()]

    if not member_ids:
        raise HTTPException(status_code=404, detail="No members found")

    events_q = select(Event).where(Event.member_id.in_(member_ids)).order_by(Event.start_time)
    result = await db.execute(events_q)
    events = result.scalars().all()

    external_events = [
        ExternalEvent(
            external_id=e.id,
            title=e.title,
            start_time=e.start_time,
            end_time=e.end_time,
            location=e.location,
            description=e.description,
            all_day=e.all_day,
            recurrence_rule=e.recurrence_rule,
        )
        for e in events
    ]

    ics_bytes = export_ics(external_events)
    return Response(
        content=ics_bytes,
        media_type="text/calendar",
        headers={"Content-Disposition": "attachment; filename=family_calendar.ics"},
    )
