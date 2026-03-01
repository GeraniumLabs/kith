"""Tool implementations that the LLM agent can invoke via function calling."""

import json
from datetime import datetime, timedelta

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.event import Event, Reminder
from src.models.family import FamilyMember

# ── OpenAI-compatible tool schemas ────────────────────────────────

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "create_event",
            "description": "Create a new calendar event for a family member.",
            "parameters": {
                "type": "object",
                "properties": {
                    "member_name": {
                        "type": "string",
                        "description": "Name of the family member this event is for",
                    },
                    "title": {"type": "string", "description": "Event title"},
                    "start_time": {
                        "type": "string",
                        "description": "Start time in ISO 8601 format (YYYY-MM-DDTHH:MM:SS)",
                    },
                    "end_time": {
                        "type": "string",
                        "description": "End time in ISO 8601 format (YYYY-MM-DDTHH:MM:SS)",
                    },
                    "location": {"type": "string", "description": "Event location (optional)"},
                    "description": {"type": "string", "description": "Event description (optional)"},
                    "recurrence_rule": {
                        "type": "string",
                        "description": "RFC 5545 RRULE (optional), e.g. FREQ=WEEKLY;BYDAY=MO,WE,FR",
                    },
                    "all_day": {"type": "boolean", "description": "Whether this is an all-day event"},
                },
                "required": ["member_name", "title", "start_time", "end_time"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_events",
            "description": "Search for events by member, date range, or keyword.",
            "parameters": {
                "type": "object",
                "properties": {
                    "member_name": {"type": "string", "description": "Filter by member name (optional)"},
                    "start_time": {"type": "string", "description": "Start of date range (ISO 8601, optional)"},
                    "end_time": {"type": "string", "description": "End of date range (ISO 8601, optional)"},
                    "search": {"type": "string", "description": "Keyword search in event titles (optional)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_availability",
            "description": "Check when one or more family members are free in a given time range.",
            "parameters": {
                "type": "object",
                "properties": {
                    "member_names": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Names of family members to check",
                    },
                    "start_time": {"type": "string", "description": "Start of range (ISO 8601)"},
                    "end_time": {"type": "string", "description": "End of range (ISO 8601)"},
                },
                "required": ["member_names", "start_time", "end_time"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_event",
            "description": "Update an existing event. Provide the event ID and fields to change.",
            "parameters": {
                "type": "object",
                "properties": {
                    "event_id": {"type": "string", "description": "ID of the event to update"},
                    "title": {"type": "string"},
                    "start_time": {"type": "string"},
                    "end_time": {"type": "string"},
                    "location": {"type": "string"},
                    "description": {"type": "string"},
                    "recurrence_rule": {"type": "string"},
                },
                "required": ["event_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_event",
            "description": "Delete/cancel an event by its ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "event_id": {"type": "string", "description": "ID of the event to delete"},
                },
                "required": ["event_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_reminder",
            "description": "Set a reminder before an event.",
            "parameters": {
                "type": "object",
                "properties": {
                    "event_id": {"type": "string", "description": "ID of the event"},
                    "minutes_before": {
                        "type": "integer",
                        "description": "How many minutes before the event to send the reminder",
                    },
                    "message": {"type": "string", "description": "Custom reminder message (optional)"},
                },
                "required": ["event_id", "minutes_before"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_members",
            "description": "List all family members and their details.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_schedule",
            "description": "Get a family member's full schedule for a specific date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "member_name": {"type": "string", "description": "Name of the family member"},
                    "date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                },
                "required": ["member_name", "date"],
            },
        },
    },
]


# ── Tool execution ────────────────────────────────────────────────

async def _resolve_member(db: AsyncSession, family_id: str, name: str) -> FamilyMember | None:
    """Find a family member by name (case-insensitive partial match)."""
    result = await db.execute(
        select(FamilyMember).where(
            and_(
                FamilyMember.family_id == family_id,
                FamilyMember.name.ilike(f"%{name}%"),
            )
        )
    )
    return result.scalars().first()


def _format_event(event: Event) -> dict:
    return {
        "id": event.id,
        "title": event.title,
        "start_time": event.start_time.isoformat(),
        "end_time": event.end_time.isoformat(),
        "location": event.location,
        "description": event.description,
        "member_id": event.member_id,
        "all_day": event.all_day,
        "recurrence_rule": event.recurrence_rule,
    }


async def execute_tool(
    tool_name: str,
    arguments: dict,
    db: AsyncSession,
    family_id: str,
) -> str:
    """Execute a tool call and return the result as a JSON string."""
    try:
        if tool_name == "create_event":
            return await _tool_create_event(db, family_id, arguments)
        elif tool_name == "query_events":
            return await _tool_query_events(db, family_id, arguments)
        elif tool_name == "check_availability":
            return await _tool_check_availability(db, family_id, arguments)
        elif tool_name == "update_event":
            return await _tool_update_event(db, arguments)
        elif tool_name == "delete_event":
            return await _tool_delete_event(db, arguments)
        elif tool_name == "set_reminder":
            return await _tool_set_reminder(db, arguments)
        elif tool_name == "list_members":
            return await _tool_list_members(db, family_id)
        elif tool_name == "get_schedule":
            return await _tool_get_schedule(db, family_id, arguments)
        else:
            return json.dumps({"error": f"Unknown tool: {tool_name}"})
    except Exception as e:
        return json.dumps({"error": str(e)})


async def _tool_create_event(db: AsyncSession, family_id: str, args: dict) -> str:
    member = await _resolve_member(db, family_id, args["member_name"])
    if not member:
        return json.dumps({"error": f"Member '{args['member_name']}' not found"})

    event = Event(
        member_id=member.id,
        title=args["title"],
        start_time=datetime.fromisoformat(args["start_time"]),
        end_time=datetime.fromisoformat(args["end_time"]),
        location=args.get("location"),
        description=args.get("description"),
        recurrence_rule=args.get("recurrence_rule"),
        all_day=args.get("all_day", False),
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return json.dumps({"success": True, "event": _format_event(event), "member_name": member.name})


async def _tool_query_events(db: AsyncSession, family_id: str, args: dict) -> str:
    members_q = select(FamilyMember.id, FamilyMember.name).where(
        FamilyMember.family_id == family_id
    )
    members_result = await db.execute(members_q)
    members_map = {row[0]: row[1] for row in members_result.all()}

    if not members_map:
        return json.dumps({"events": [], "message": "No members in this family"})

    q = select(Event).where(Event.member_id.in_(list(members_map.keys())))

    if "member_name" in args and args["member_name"]:
        member = await _resolve_member(db, family_id, args["member_name"])
        if member:
            q = q.where(Event.member_id == member.id)

    if "start_time" in args and args["start_time"]:
        q = q.where(Event.end_time >= datetime.fromisoformat(args["start_time"]))
    if "end_time" in args and args["end_time"]:
        q = q.where(Event.start_time <= datetime.fromisoformat(args["end_time"]))
    if "search" in args and args["search"]:
        q = q.where(Event.title.ilike(f"%{args['search']}%"))

    q = q.order_by(Event.start_time).limit(50)
    result = await db.execute(q)
    events = result.scalars().all()

    return json.dumps({
        "events": [
            {**_format_event(e), "member_name": members_map.get(e.member_id, "Unknown")}
            for e in events
        ],
        "count": len(events),
    })


async def _tool_check_availability(db: AsyncSession, family_id: str, args: dict) -> str:
    member_ids = []
    member_names_resolved = []
    for name in args["member_names"]:
        member = await _resolve_member(db, family_id, name)
        if member:
            member_ids.append(member.id)
            member_names_resolved.append(member.name)

    if not member_ids:
        return json.dumps({"error": "No matching members found"})

    start = datetime.fromisoformat(args["start_time"])
    end = datetime.fromisoformat(args["end_time"])

    q = select(Event).where(
        and_(
            Event.member_id.in_(member_ids),
            Event.end_time > start,
            Event.start_time < end,
        )
    ).order_by(Event.start_time)

    result = await db.execute(q)
    busy_events = result.scalars().all()

    # Merge busy intervals
    intervals = sorted([(e.start_time, e.end_time) for e in busy_events])
    merged: list[tuple[datetime, datetime]] = []
    for s, e in intervals:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    # Compute free slots
    free_slots = []
    cursor = start
    for bs, be in merged:
        if cursor < bs:
            free_slots.append({"start": cursor.isoformat(), "end": bs.isoformat()})
        cursor = max(cursor, be)
    if cursor < end:
        free_slots.append({"start": cursor.isoformat(), "end": end.isoformat()})

    return json.dumps({
        "members_checked": member_names_resolved,
        "free_slots": free_slots,
        "busy_events_count": len(busy_events),
    })


async def _tool_update_event(db: AsyncSession, args: dict) -> str:
    event = await db.get(Event, args["event_id"])
    if not event:
        return json.dumps({"error": "Event not found"})

    for field in ["title", "location", "description", "recurrence_rule"]:
        if field in args and args[field] is not None:
            setattr(event, field, args[field])
    for field in ["start_time", "end_time"]:
        if field in args and args[field]:
            setattr(event, field, datetime.fromisoformat(args[field]))

    await db.commit()
    await db.refresh(event)
    return json.dumps({"success": True, "event": _format_event(event)})


async def _tool_delete_event(db: AsyncSession, args: dict) -> str:
    event = await db.get(Event, args["event_id"])
    if not event:
        return json.dumps({"error": "Event not found"})
    title = event.title
    await db.delete(event)
    await db.commit()
    return json.dumps({"success": True, "deleted_event_title": title})


async def _tool_set_reminder(db: AsyncSession, args: dict) -> str:
    event = await db.get(Event, args["event_id"])
    if not event:
        return json.dumps({"error": "Event not found"})

    remind_at = event.start_time - timedelta(minutes=args["minutes_before"])
    reminder = Reminder(
        event_id=args["event_id"],
        remind_at=remind_at,
        message=args.get("message"),
    )
    db.add(reminder)
    await db.commit()
    await db.refresh(reminder)
    return json.dumps({
        "success": True,
        "reminder_id": reminder.id,
        "remind_at": remind_at.isoformat(),
        "event_title": event.title,
    })


async def _tool_list_members(db: AsyncSession, family_id: str) -> str:
    result = await db.execute(
        select(FamilyMember).where(FamilyMember.family_id == family_id).order_by(FamilyMember.name)
    )
    members = result.scalars().all()
    return json.dumps({
        "members": [
            {"id": m.id, "name": m.name, "color": m.color, "timezone": m.timezone, "email": m.email}
            for m in members
        ]
    })


async def _tool_get_schedule(db: AsyncSession, family_id: str, args: dict) -> str:
    member = await _resolve_member(db, family_id, args["member_name"])
    if not member:
        return json.dumps({"error": f"Member '{args['member_name']}' not found"})

    date = datetime.strptime(args["date"], "%Y-%m-%d")
    day_start = date.replace(hour=0, minute=0, second=0)
    day_end = date.replace(hour=23, minute=59, second=59)

    q = select(Event).where(
        and_(
            Event.member_id == member.id,
            Event.end_time >= day_start,
            Event.start_time <= day_end,
        )
    ).order_by(Event.start_time)

    result = await db.execute(q)
    events = result.scalars().all()

    return json.dumps({
        "member_name": member.name,
        "date": args["date"],
        "events": [_format_event(e) for e in events],
        "event_count": len(events),
    })
