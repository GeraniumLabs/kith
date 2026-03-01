"""Tests for the Family Calendar API."""

import pytest
from httpx import ASGITransport, AsyncClient

from src.database import Base, engine, init_db
from src.main import app


@pytest.fixture(autouse=True)
async def setup_db():
    """Create tables before each test, drop after."""
    await init_db()
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


async def test_create_family(client):
    resp = await client.post("/api/families", json={"name": "Test Family"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Test Family"
    assert "id" in data


async def test_create_member(client):
    # Create family first
    fam = await client.post("/api/families", json={"name": "Test Family"})
    family_id = fam.json()["id"]

    resp = await client.post(
        f"/api/families/{family_id}/members",
        json={"name": "Alice", "color": "#EF4444"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Alice"
    assert data["color"] == "#EF4444"


async def test_list_members(client):
    fam = await client.post("/api/families", json={"name": "Test Family"})
    family_id = fam.json()["id"]

    await client.post(f"/api/families/{family_id}/members", json={"name": "Alice"})
    await client.post(f"/api/families/{family_id}/members", json={"name": "Bob"})

    resp = await client.get(f"/api/families/{family_id}/members")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    names = {m["name"] for m in data}
    assert names == {"Alice", "Bob"}


async def test_create_and_query_events(client):
    # Setup
    fam = await client.post("/api/families", json={"name": "Test Family"})
    family_id = fam.json()["id"]
    member = await client.post(f"/api/families/{family_id}/members", json={"name": "Alice"})
    member_id = member.json()["id"]

    # Create event
    resp = await client.post("/api/events", json={
        "member_id": member_id,
        "title": "Soccer Practice",
        "start_time": "2026-03-15T10:00:00",
        "end_time": "2026-03-15T11:30:00",
        "location": "City Park",
    })
    assert resp.status_code == 200
    event = resp.json()
    assert event["title"] == "Soccer Practice"

    # Query events
    resp = await client.get(f"/api/events?family_id={family_id}")
    assert resp.status_code == 200
    events = resp.json()
    assert len(events) == 1
    assert events[0]["title"] == "Soccer Practice"


async def test_event_update_and_delete(client):
    fam = await client.post("/api/families", json={"name": "Test Family"})
    family_id = fam.json()["id"]
    member = await client.post(f"/api/families/{family_id}/members", json={"name": "Alice"})
    member_id = member.json()["id"]

    event_resp = await client.post("/api/events", json={
        "member_id": member_id,
        "title": "Meeting",
        "start_time": "2026-03-15T14:00:00",
        "end_time": "2026-03-15T15:00:00",
    })
    event_id = event_resp.json()["id"]

    # Update
    resp = await client.patch(f"/api/events/{event_id}", json={"title": "Team Meeting"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "Team Meeting"

    # Delete
    resp = await client.delete(f"/api/events/{event_id}")
    assert resp.status_code == 200

    # Verify deleted
    resp = await client.get(f"/api/events/{event_id}")
    assert resp.status_code == 404


async def test_availability_check(client):
    fam = await client.post("/api/families", json={"name": "Test Family"})
    family_id = fam.json()["id"]
    alice = await client.post(f"/api/families/{family_id}/members", json={"name": "Alice"})
    alice_id = alice.json()["id"]
    bob = await client.post(f"/api/families/{family_id}/members", json={"name": "Bob"})
    bob_id = bob.json()["id"]

    # Alice busy 10-12
    await client.post("/api/events", json={
        "member_id": alice_id,
        "title": "Alice Meeting",
        "start_time": "2026-03-15T10:00:00",
        "end_time": "2026-03-15T12:00:00",
    })

    # Bob busy 11-13
    await client.post("/api/events", json={
        "member_id": bob_id,
        "title": "Bob Meeting",
        "start_time": "2026-03-15T11:00:00",
        "end_time": "2026-03-15T13:00:00",
    })

    # Check availability 9-17
    resp = await client.get("/api/availability", params={
        "member_ids": [alice_id, bob_id],
        "start": "2026-03-15T09:00:00",
        "end": "2026-03-15T17:00:00",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["free_slots"]) > 0
    assert len(data["busy_events"]) == 2


async def test_create_reminder(client):
    fam = await client.post("/api/families", json={"name": "Test Family"})
    family_id = fam.json()["id"]
    member = await client.post(f"/api/families/{family_id}/members", json={"name": "Alice"})
    member_id = member.json()["id"]

    event = await client.post("/api/events", json={
        "member_id": member_id,
        "title": "Dentist",
        "start_time": "2026-03-20T14:00:00",
        "end_time": "2026-03-20T15:00:00",
    })
    event_id = event.json()["id"]

    # Set reminder 30 min before
    resp = await client.post("/api/reminders", json={
        "event_id": event_id,
        "minutes_before": 30,
        "message": "Don't forget the dentist!",
    })
    assert resp.status_code == 200
    reminder = resp.json()
    assert reminder["message"] == "Don't forget the dentist!"
    assert "2026-03-20T13:30:00" in reminder["remind_at"]
