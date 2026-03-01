"""iCal (.ics) file import and export."""

from datetime import datetime

from icalendar import Calendar, Event as ICalEvent

from src.calendar_sync.base import ExternalEvent


def parse_ics(ics_content: str | bytes) -> list[ExternalEvent]:
    """Parse an .ics file and return a list of ExternalEvent objects."""
    cal = Calendar.from_ical(ics_content)
    events = []

    for component in cal.walk():
        if component.name != "VEVENT":
            continue

        uid = str(component.get("UID", ""))
        summary = str(component.get("SUMMARY", "(No title)"))
        dtstart = component.get("DTSTART")
        dtend = component.get("DTEND")
        location = component.get("LOCATION")
        description = component.get("DESCRIPTION")
        rrule = component.get("RRULE")

        start_dt = dtstart.dt if dtstart else datetime.now()
        end_dt = dtend.dt if dtend else start_dt

        # Handle date-only (all-day) events
        all_day = not isinstance(start_dt, datetime)
        if all_day:
            start_dt = datetime.combine(start_dt, datetime.min.time())
            end_dt = datetime.combine(end_dt, datetime.min.time())

        events.append(
            ExternalEvent(
                external_id=uid,
                title=summary,
                start_time=start_dt,
                end_time=end_dt,
                location=str(location) if location else None,
                description=str(description) if description else None,
                all_day=all_day,
                recurrence_rule=rrule.to_ical().decode() if rrule else None,
            )
        )

    return events


def export_ics(events: list[ExternalEvent], calendar_name: str = "Family Calendar") -> bytes:
    """Export events to iCal (.ics) format."""
    cal = Calendar()
    cal.add("prodid", "-//Family Calendar//EN")
    cal.add("version", "2.0")
    cal.add("x-wr-calname", calendar_name)

    for event in events:
        ical_event = ICalEvent()
        ical_event.add("uid", event.external_id)
        ical_event.add("summary", event.title)
        ical_event.add("dtstart", event.start_time)
        ical_event.add("dtend", event.end_time)

        if event.location:
            ical_event.add("location", event.location)
        if event.description:
            ical_event.add("description", event.description)
        if event.recurrence_rule:
            # Parse the RRULE string back into icalendar format
            ical_event.add("rrule", _parse_rrule_string(event.recurrence_rule))

        cal.add_component(ical_event)

    return cal.to_ical()


def _parse_rrule_string(rrule_str: str) -> dict:
    """Parse an RRULE string like 'FREQ=WEEKLY;BYDAY=MO,WE' into a dict."""
    result = {}
    # Remove 'RRULE:' prefix if present
    rrule_str = rrule_str.replace("RRULE:", "")
    for part in rrule_str.split(";"):
        if "=" in part:
            key, value = part.split("=", 1)
            if "," in value:
                result[key.lower()] = value.split(",")
            else:
                try:
                    result[key.lower()] = int(value)
                except ValueError:
                    result[key.lower()] = value
    return result
