"""FF_community API.

Run locally:  uvicorn app.main:app --reload --port 8000
API docs:     http://localhost:8000/docs
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import db
from .api import community, questions
from .config import get_settings

log = logging.getLogger("ff_community")

app = FastAPI(title="FF_community API", version="0.1.0")

# Lets the website (a different port/address) call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    """Is the API running? Used by the website and, later, the AWS load balancer."""
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    """Can the API reach the database?"""
    try:
        db.ping()
    except Exception as e:  # never leak connection details to the caller
        log.warning("database health check failed: %s", e)
        return JSONResponse(status_code=503, content={"status": "error", "detail": "database unreachable"})
    return {"status": "ok"}


app.include_router(questions.router)
app.include_router(community.router)
