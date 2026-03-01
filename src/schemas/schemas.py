from datetime import datetime

from pydantic import BaseModel, Field


# ── Family ────────────────────────────────────────────────────────

class FamilyCreate(BaseModel):
    name: str


class FamilyRead(BaseModel):
    id: str
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Family Member ─────────────────────────────────────────────────

class MemberCreate(BaseModel):
    name: str
    color: str = "#3B82F6"
    timezone: str = "UTC"
    email: str | None = None


class MemberUpdate(BaseModel):
    name: str | None = None
    color: str | None = None
    timezone: str | None = None
    email: str | None = None


class MemberRead(BaseModel):
    id: str
    family_id: str
    name: str
    color: str
    timezone: str
    email: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Event ─────────────────────────────────────────────────────────

class EventCreate(BaseModel):
    member_id: str
    title: str
    description: str | None = None
    location: str | None = None
    start_time: datetime
    end_time: datetime
    all_day: bool = False
    recurrence_rule: str | None = None


class EventUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    location: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    all_day: bool | None = None
    recurrence_rule: str | None = None


class EventRead(BaseModel):
    id: str
    member_id: str
    title: str
    description: str | None
    location: str | None
    start_time: datetime
    end_time: datetime
    all_day: bool
    recurrence_rule: str | None
    source: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Reminder ──────────────────────────────────────────────────────

class ReminderCreate(BaseModel):
    event_id: str
    minutes_before: int = Field(ge=0, description="Minutes before the event to send reminder")
    message: str | None = None
    channel: str = "in_app"


class ReminderRead(BaseModel):
    id: str
    event_id: str
    remind_at: datetime
    message: str | None
    channel: str
    delivered: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Chat ──────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    family_id: str
    message: str
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    reply: str
    conversation_id: str
    events_created: list[EventRead] = []
    events_modified: list[EventRead] = []


# ── Availability ──────────────────────────────────────────────────

class AvailabilityQuery(BaseModel):
    member_ids: list[str]
    start_time: datetime
    end_time: datetime


class FreeSlot(BaseModel):
    start: datetime
    end: datetime


class AvailabilityResponse(BaseModel):
    free_slots: list[FreeSlot]
    busy_events: list[EventRead]
