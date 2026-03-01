"""Background reminder scheduler using APScheduler."""

import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import and_, select

from src.database import async_session
from src.models.event import Event, Reminder
from src.models.family import FamilyMember

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def check_and_deliver_reminders() -> None:
    """Check for pending reminders and deliver them."""
    now = datetime.now(timezone.utc)

    async with async_session() as db:
        result = await db.execute(
            select(Reminder, Event, FamilyMember)
            .join(Event, Reminder.event_id == Event.id)
            .join(FamilyMember, Event.member_id == FamilyMember.id)
            .where(
                and_(
                    Reminder.delivered == False,  # noqa: E712
                    Reminder.remind_at <= now,
                )
            )
        )
        rows = result.all()

        for reminder, event, member in rows:
            try:
                await _deliver_reminder(reminder, event, member)
                reminder.delivered = True
                logger.info(
                    "Delivered reminder for '%s' to %s (channel: %s)",
                    event.title,
                    member.name,
                    reminder.channel,
                )
            except Exception:
                logger.exception("Failed to deliver reminder %s", reminder.id)

        await db.commit()
        if rows:
            logger.info("Processed %d reminders", len(rows))


async def _deliver_reminder(reminder: Reminder, event: Event, member: FamilyMember) -> None:
    """Deliver a reminder via the configured channel.

    In a production app, this would integrate with:
    - Push notification services (FCM, APNs)
    - Email (SendGrid, SES)
    - SMS (Twilio)
    - Webhook endpoints

    For now, we log it and store it as delivered for the in-app notification system.
    """
    message = reminder.message or f"Reminder: {event.title}"
    start_str = event.start_time.strftime("%b %d at %I:%M %p")

    notification = {
        "member_id": member.id,
        "member_name": member.name,
        "event_id": event.id,
        "event_title": event.title,
        "event_start": start_str,
        "event_location": event.location,
        "message": message,
        "channel": reminder.channel,
    }

    if reminder.channel == "in_app":
        # Store for retrieval by the frontend polling /api/notifications
        logger.info("IN-APP notification: %s", notification)
    elif reminder.channel == "email":
        logger.info("EMAIL notification (not configured): %s", notification)
    elif reminder.channel == "push":
        logger.info("PUSH notification (not configured): %s", notification)
    else:
        logger.warning("Unknown reminder channel: %s", reminder.channel)


def start_scheduler() -> None:
    """Start the background reminder scheduler."""
    scheduler.add_job(
        check_and_deliver_reminders,
        "interval",
        seconds=30,
        id="reminder_check",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Reminder scheduler started (checking every 30s)")


def stop_scheduler() -> None:
    """Stop the background scheduler."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Reminder scheduler stopped")
