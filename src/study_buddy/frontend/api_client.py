"""The only place the frontend talks to the backend. Every page calls these functions."""

import httpx

from study_buddy.frontend.config import settings

# in docker this is http://backend:8000, locally it's localhost.
# HttpUrl adds a "/" at the end, so we strip it to avoid "//upload"
API_URL = str(settings.API_URL).rstrip("/")

# the backend asks for this key on every endpoint except /health (#94).
# No API_KEY set: send no header, same as before
HEADERS = {"X-API-Key": settings.API_KEY} if settings.API_KEY else {}


def check_health() -> dict:
    response = httpx.get(f"{API_URL}/health", timeout=5)
    response.raise_for_status()
    return response.json()


def upload_file(filename: str, content: bytes) -> dict:
    # ingestion can take a while (chunking + embeddings), so a longer timeout
    response = httpx.post(
        f"{API_URL}/upload",
        files={"file": (filename, content)},
        headers=HEADERS,
        timeout=120,
    )
    response.raise_for_status()
    return response.json()


def error_message(error: httpx.HTTPError) -> str:
    # show the backend's own message ("Cannot load ...: the file is empty.") if there is one
    if isinstance(error, httpx.HTTPStatusError):
        try:
            return error.response.json()["detail"]
        except (ValueError, KeyError):
            return f"Backend error {error.response.status_code}"
    return f"Can't reach the backend at {API_URL}"


def ask(question: str) -> dict:
    # returns the Answer shape: {"answer": "...", "sources": [...]}
    # the agent can take a while to think, so a longer timeout
    response = httpx.post(
        f"{API_URL}/ask", json={"question": question}, headers=HEADERS, timeout=120
    )
    response.raise_for_status()
    return response.json()


def upload_youtube(url: str) -> dict:
    # backend fetches the transcript and ingests it, so same long timeout as upload
    response = httpx.post(
        f"{API_URL}/youtube", json={"url": url}, headers=HEADERS, timeout=120
    )
    response.raise_for_status()
    return response.json()


def list_documents() -> list[dict]:
    # newest first: [{"id", "filename", "source_type", "status", "created_at"}, ...]
    response = httpx.get(f"{API_URL}/documents", headers=HEADERS, timeout=10)
    response.raise_for_status()
    return response.json()
