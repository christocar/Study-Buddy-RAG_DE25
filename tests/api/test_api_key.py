# test_api_key.py - the API key check (#94)

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from study_buddy.api.auth import require_api_key

KEY = "k" * 40

# a small app with one locked endpoint, so no Postgres or LLM is needed
app = FastAPI()


@app.get("/locked", dependencies=[Depends(require_api_key)])
def locked():
    return {"ok": True}


client = TestClient(app)


def test_no_key_gives_401(monkeypatch):
    monkeypatch.setenv("API_KEY", KEY)
    assert client.get("/locked").status_code == 401


def test_wrong_key_gives_401(monkeypatch):
    monkeypatch.setenv("API_KEY", KEY)
    assert client.get("/locked", headers={"X-API-Key": "wrong"}).status_code == 401


def test_right_key_gives_200(monkeypatch):
    monkeypatch.setenv("API_KEY", KEY)
    assert client.get("/locked", headers={"X-API-Key": KEY}).status_code == 200
