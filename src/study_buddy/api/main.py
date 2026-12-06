import logging
import os

from fastapi import Depends, FastAPI

from study_buddy.api import ask, documents, health, upload, youtube
from study_buddy.api.auth import require_api_key
from study_buddy.tracing import setup_tracing

# turn Logfire on once, when the app starts. No LOGFIRE_TOKEN means nothing is sent
setup_tracing()

# the issue asks for this: say at startup when the check is off
if not os.getenv("API_KEY"):
    logging.getLogger(__name__).warning("API_KEY is not set: the key check is off")

# the one and only app, it just plugs in the routers
app = FastAPI(title="Study Buddy")

# /health stays open, so Docker and Azure can check that the app is up
app.include_router(health.router)

# every other endpoint needs the key (#94)
app.include_router(upload.router, dependencies=[Depends(require_api_key)])
app.include_router(ask.router, dependencies=[Depends(require_api_key)])
app.include_router(youtube.router, dependencies=[Depends(require_api_key)])
app.include_router(documents.router, dependencies=[Depends(require_api_key)])  # Storage
