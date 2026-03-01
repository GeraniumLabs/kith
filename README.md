# Family Calendar AI Secretary

An LLM-first family calendar app that acts as your family's personal secretary. Talk to it naturally — it tracks who is where, when, and for how long. Schedule events, set reminders, check availability, and sync with your existing calendars.

## Features

- **Natural Language Interface** — Chat with your calendar like texting a real assistant
- **Multi-Member Scheduling** — Track events for every family member with color-coded calendars
- **Availability Checking** — "When are Alice and Bob both free this Saturday?"
- **Smart Reminders** — Set reminders with natural language: "Remind me 30 minutes before the dentist"
- **Calendar Sync** — Google Calendar, Outlook/365, CalDAV (Apple/Nextcloud), iCal import/export
- **Any LLM** — Works with OpenAI, Anthropic Claude, Google Gemini, Ollama (local), Azure, and more via [LiteLLM](https://github.com/BerriAI/litellm)

## Architecture

```
User Chat → FastAPI /chat → LLM (via LiteLLM) → Tool Calls → DB/Calendar APIs → Response
```

The AI has access to 8 tools: `create_event`, `query_events`, `check_availability`, `update_event`, `delete_event`, `set_reminder`, `list_members`, `get_schedule`. It decides which to call based on your natural language input.

## Quick Start

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env — set your LLM provider and API key
```

### 2. Run with Docker Compose

```bash
docker compose up
```

- Backend: http://localhost:8000 (API docs at http://localhost:8000/docs)
- Frontend: http://localhost:5173

### 3. Or run locally

**Backend:**

```bash
pip install -e ".[dev]"
uvicorn src.main:app --reload
```

**Frontend:**

```bash
cd frontend
npm install
npm run dev
```

## LLM Configuration

Set your preferred provider in `.env`:

| Provider | `LLM_PROVIDER` | `LLM_MODEL` | API Key Env Var |
|----------|----------------|-------------|-----------------|
| OpenAI | `openai` | `gpt-4o` | `OPENAI_API_KEY` |
| Anthropic | `anthropic` | `claude-sonnet-4-20250514` | `ANTHROPIC_API_KEY` |
| Google | `gemini` | `gemini-pro` | `GEMINI_API_KEY` |
| Ollama (local) | `ollama` | `llama3` | — |
| Azure OpenAI | `azure` | `your-deployment` | `AZURE_API_KEY` |

## Calendar Integrations

### Google Calendar
1. Create OAuth credentials in [Google Cloud Console](https://console.cloud.google.com/)
2. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`
3. Connect via: `GET /api/calendars/google/auth`

### Microsoft Outlook
1. Register app in [Azure Portal](https://portal.azure.com/)
2. Set `OUTLOOK_CLIENT_ID` and `OUTLOOK_CLIENT_SECRET` in `.env`
3. Connect via: `GET /api/calendars/outlook/auth`

### CalDAV (Apple Calendar, Nextcloud, Radicale)
Set `CALDAV_URL`, `CALDAV_USERNAME`, `CALDAV_PASSWORD` in `.env`.

### iCal Import/Export
- Import: `POST /api/calendars/import/ics` (upload .ics file)
- Export: `GET /api/calendars/export/ics?family_id=...`

## API Endpoints

### Chat (Primary Interface)
- `POST /api/chat` — Send a natural language message

### Members
- `POST /api/families` — Create a family
- `POST /api/families/{id}/members` — Add a member
- `GET /api/families/{id}/members` — List members

### Events
- `POST /api/events` — Create event
- `GET /api/events?family_id=...` — Query events (with filters)
- `PATCH /api/events/{id}` — Update event
- `DELETE /api/events/{id}` — Delete event

### Availability
- `GET /api/availability?member_ids=...&start=...&end=...`

### Reminders
- `POST /api/reminders` — Set a reminder

Full API docs available at `http://localhost:8000/docs` when running.

## Example Conversations

> **You:** Schedule soccer practice for Emma every Saturday at 10am starting next week
>
> **AI:** Done! I've created a recurring event "Soccer Practice" for Emma every Saturday at 10:00 AM. The first one is on March 7th. Would you like me to set a reminder?

> **You:** When are all the kids free this weekend?
>
> **AI:** Looking at Saturday and Sunday... Emma has soccer at 10am Saturday, and Jake has a birthday party Sunday 2-4pm. They're both free Saturday afternoon and Sunday morning.

> **You:** Remind me about the dentist tomorrow
>
> **AI:** I've set a reminder for your dentist appointment tomorrow at 2:00 PM. I'll notify you 30 minutes before. Anything else?

## Running Tests

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

## Project Structure

```
family-calendar/
├── src/
│   ├── main.py              # FastAPI app + lifecycle
│   ├── config.py             # Pydantic settings
│   ├── database.py           # SQLAlchemy async setup
│   ├── models/               # ORM models (Family, Event, Reminder)
│   ├── schemas/              # Pydantic request/response schemas
│   ├── api/                  # REST endpoints (chat, events, members, calendars)
│   ├── llm/provider.py       # LiteLLM wrapper + agent loop
│   ├── agent/
│   │   ├── tools.py          # Tool implementations (8 calendar tools)
│   │   └── prompts.py        # System prompt for the AI secretary
│   ├── calendar_sync/        # Google, Outlook, CalDAV, iCal adapters
│   └── scheduler/            # APScheduler reminder delivery
├── frontend/                 # React + Vite chat UI
├── tests/
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

## License

MIT
