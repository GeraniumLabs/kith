from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.models.event import Event, Reminder
from src.models.family import FamilyMember
from src.schemas.schemas import (
    AvailabilityResponse,
    EventCreate,
    EventRead,
    EventUpdate,
    FreeSlot,
    ReminderCreate,
    ReminderRead,
)

router = APIRouter(prefix="/api", tags=["events"])


# ── Events CRUD ───────────────────────────────────────────────────

@router.post("/events", response_model=EventRead)
async def create_event(body: EventCreate, db: AsyncSession = Depends(get_db)):
    member = await db.get(FamilyMember, body.member_id)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    event = Event(**body.model_dump())
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return event


@router.get("/events", response_model=list[EventRead])
async def list_events(
    family_id: str,
    member_id: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    search: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Query events with optional filters."""
    # Get all member IDs for this family
    members_q = select(FamilyMember.id).where(FamilyMember.family_id == family_id)
    members_result = await db.execute(members_q)
    member_ids = [row[0] for row in members_result.all()]

    if not member_ids:
        return []

    q = select(Event).where(Event.member_id.in_(member_ids))

    if member_id:
        q = q.where(Event.member_id == member_id)
    if start:
        q = q.where(Event.end_time >= start)
    if end:
        q = q.where(Event.start_time <= end)
    if search:
        q = q.where(Event.title.ilike(f"%{search}%"))

    q = q.order_by(Event.start_time)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/events/{event_id}", response_model=EventRead)
async def get_event(event_id: str, db: AsyncSession = Depends(get_db)):
    event = await db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


@router.patch("/events/{event_id}", response_model=EventRead)
async def update_event(event_id: str, body: EventUpdate, db: AsyncSession = Depends(get_db)):
    event = await db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(event, key, value)
    await db.commit()
    await db.refresh(event)
    return event


@router.delete("/events/{event_id}")
async def delete_event(event_id: str, db: AsyncSession = Depends(get_db)):
    event = await db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    await db.delete(event)
    await db.commit()
    return {"ok": True}


# ── Availability ──────────────────────────────────────────────────

@router.get("/availability", response_model=AvailabilityResponse)
async def check_availability(
    member_ids: list[str] = Query(...),
    start: datetime = Query(...),
    end: datetime = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Find free/busy slots for the given members in a time range."""
    q = select(Event).where(
        and_(
            Event.member_id.in_(member_ids),
            Event.end_time > start,
            Event.start_time < end,
        )
    ).order_by(Event.start_time)

    result = await db.execute(q)
    busy_events = result.scalars().all()

    # Compute free slots by merging busy intervals
    busy_intervals: list[tuple[datetime, datetime]] = []
    for ev in busy_events:
        busy_intervals.append((ev.start_time, ev.end_time))

    # Merge overlapping intervals
    merged: list[tuple[datetime, datetime]] = []
    for interval in sorted(busy_intervals):
        if merged and interval[0] <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], interval[1]))
        else:
            merged.append(interval)

    # Derive free slots
    free_slots: list[FreeSlot] = []
    cursor = start
    for busy_start, busy_end in merged:
        if cursor < busy_start:
            free_slots.append(FreeSlot(start=cursor, end=busy_start))
        cursor = max(cursor, busy_end)
    if cursor < end:
        free_slots.append(FreeSlot(start=cursor, end=end))

    return AvailabilityResponse(
        free_slots=free_slots,
        busy_events=[EventRead.model_validate(e) for e in busy_events],
    )


# ── Reminders ─────────────────────────────────────────────────────

@router.post("/reminders", response_model=ReminderRead)
async def create_reminder(body: ReminderCreate, db: AsyncSession = Depends(get_db)):
    event = await db.get(Event, body.event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    remind_at = event.start_time - timedelta(minutes=body.minutes_before)
    reminder = Reminder(
        event_id=body.event_id,
        remind_at=remind_at,
        message=body.message,
        channel=body.channel,
    )
    db.add(reminder)
    await db.commit()
    await db.refresh(reminder)
    return reminder


@router.get("/events/{event_id}/reminders", response_model=list[ReminderRead])
async def list_reminders(event_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Reminder).where(Reminder.event_id == event_id).order_by(Reminder.remind_at)
    )
    return result.scalars().all()


@router.delete("/reminders/{reminder_id}")
async def delete_reminder(reminder_id: str, db: AsyncSession = Depends(get_db)):
    reminder = await db.get(Reminder, reminder_id)
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")
    await db.delete(reminder)
    await db.commit()
    return {"ok": True}
