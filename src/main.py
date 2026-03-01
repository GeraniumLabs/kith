"""Family Calendar AI Secretary — FastAPI application."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.calendars import router as calendars_router
from src.api.chat import router as chat_router
from src.api.events import router as events_router
from src.api.members import router as members_router
from src.config import settings
from src.database import init_db
from src.scheduler.reminders import start_scheduler, stop_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    logger.info("Starting Family Calendar AI Secretary...")
    await init_db()
    start_scheduler()
    logger.info("Ready! API docs at http://%s:%d/docs", settings.app_host, settings.app_port)
    yield
    stop_scheduler()
    logger.info("Shutting down.")


app = FastAPI(
    title="Family Calendar AI Secretary",
    description="An LLM-first family calendar app — your family's personal secretary.",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(chat_router)
app.include_router(members_router)
app.include_router(events_router)
app.include_router(calendars_router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "family-calendar"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=True,
    )
