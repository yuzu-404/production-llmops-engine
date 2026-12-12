from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from src.agent.backend import run
from src.cache.semantic_cache import db, initialize
from src.telemetry.tracing import provider


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield
    provider.shutdown()


app = FastAPI(lifespan=lifespan)


class Chat(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(min_length=1, max_length=100)
    force_refresh: bool = False


@app.post("/api/chat")
def chat(request: Chat):
    return run(request.message, request.session_id, request.force_refresh)


@app.get("/health")
def health():
    return {"redis": db.ping()}


@app.get("/metrics")
def metrics():
    return {k.decode(): float(v) for k, v in db.hgetall("ops:stats").items()}


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))
