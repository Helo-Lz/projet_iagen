"""
FastAPI application entry point for UsAIn Bot.

Initializes the database on startup and registers all API routers.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.routers import audio, chat, profile, program, sessions

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database and agent on startup."""
    logger.info("Starting UsAIn Bot...")
    init_db()
    logger.info("Database initialized")
    yield
    logger.info("Shutting down UsAIn Bot...")


app = FastAPI(
    title="UsAIn Bot API",
    description="AI Running Coach - Programme d'entraînement personnalisé",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(profile.router, prefix="/api", tags=["Profile"])
app.include_router(program.router, prefix="/api", tags=["Program"])
app.include_router(sessions.router, prefix="/api", tags=["Sessions"])
app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(audio.router, prefix="/api", tags=["Audio"])


@app.get("/api/health")
def health_check():
    """Simple health check endpoint."""
    return {"status": "ok", "app": "UsAIn Bot"}
