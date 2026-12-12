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
    stats = db.hgetall("ops:stats")
    if not isinstance(stats, dict):
        raise TypeError("Expected a Redis hash")
    return {k.decode(): float(v) for k, v in stats.items()}


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/trace/{trace_id}")
def trace_link(trace_id: str):
    import os
    import re
    import httpx
    from fastapi import HTTPException
    from fastapi.responses import RedirectResponse
    if not re.fullmatch("[0-9a-f]{32}", trace_id):
        raise HTTPException(400, "Invalid trace ID")
    projects = httpx.get(os.getenv("OTLP_ENDPOINT", "http://phoenix:6006/v1/traces").removesuffix("/v1/traces") + "/v1/projects", headers={"Authorization": "Bearer " + os.environ["PHOENIX_API_KEY"]} if os.getenv("PHOENIX_API_KEY") else {}, timeout=5).raise_for_status().json()
    project = next((p for p in projects["data"] if p["name"] == "week10"), None)
    if project is None:
        raise HTTPException(503, "Trace export is pending. Retry in a few seconds.")
    base = os.getenv("PHOENIX_PUBLIC_URL", "http://localhost:6006").rstrip("/")
    return RedirectResponse(f"{base}/projects/{project['id']}/traces/{trace_id}")
