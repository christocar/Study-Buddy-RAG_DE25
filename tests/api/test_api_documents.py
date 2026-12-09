# test_api_documents.py - Tests for GET /documents without Postgres
#
# monkeypatch swaps get_connection and read_documents in api/documents.py for
# fakes during one test, so no database is needed. Same trick as test_api_upload.py.

from contextlib import nullcontext
from datetime import datetime

from fastapi.testclient import TestClient

from study_buddy.api import documents
from study_buddy.api.main import app
from study_buddy.models import DocumentInfo

client = TestClient(app)


def use_fake_storage(monkeypatch, rows):
    # nullcontext() works in a with block and does nothing, like a fake connection
    monkeypatch.setattr(documents, "get_connection", lambda: nullcontext())
    # the fake ignores conn and always returns the rows the test chose
    monkeypatch.setattr(documents, "read_documents", lambda conn: rows)


def make_two_documents():
    return [
        DocumentInfo(
            id=2,
            filename="week2.pdf",
            source_type="pdf",
            status="ready",
            created_at=datetime(2026, 11, 30, 10, 15, 7),
        ),
        # no status given, so it is None
        DocumentInfo(
            id=1,
            filename="notes.txt",
            source_type="txt",
            created_at=datetime(2026, 11, 29, 9, 0, 0),
        ),
    ]


# T1: a list with the five fields, in the order the fake gave
def test_documents_returns_a_list_with_the_five_fields(monkeypatch):
    use_fake_storage(monkeypatch, make_two_documents())

    response = client.get("/documents")

    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body] == [2, 1]
    assert set(body[0]) == {"id", "filename", "source_type", "status", "created_at"}
    assert body[0]["filename"] == "week2.pdf"


# T2: no documents gives an empty list, not an error
def test_documents_empty_list(monkeypatch):
    use_fake_storage(monkeypatch, [])

    response = client.get("/documents")

    assert response.status_code == 200
    assert response.json() == []


# T3: created_at goes out as ISO text, and a missing status is null
def test_created_at_is_iso_text_and_missing_status_is_null(monkeypatch):
    use_fake_storage(monkeypatch, make_two_documents())

    body = client.get("/documents").json()

    assert body[0]["created_at"] == "2026-11-30T10:15:07"
    assert body[0]["status"] == "ready"
    assert body[1]["status"] is None


# T4: the route is registered in the app
def test_documents_route_is_registered():
    assert "/documents" in app.openapi()["paths"]
