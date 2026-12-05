# Frontend: upload and ask

```text
UPLOAD  1_Upload.py → api_client.upload_file()    → POST /upload  → ingest_file()
VIDEO   1_Upload.py → api_client.upload_youtube() → POST /youtube → ingest_document()
ASK     2_Ask.py    → api_client.ask()            → POST /ask     → retrieve() → generate()
LIST    3_Documents.py → api_client.list_documents() → GET /documents → read_documents()
```

## Rules

- **All backend calls go in `api_client.py`.** Pages never use `httpx` themselves.
- **Endpoints with blocking work are plain `def`**, not `async def`, so the backend doesn't freeze.
- **Pages read plain dicts**, not `models.py`. The frontend never imports backend code.
- **Settings live in `config.py`** (pydantic-settings): `API_URL` and the optional `API_KEY`, checked when the page starts.
- **New file type?** Add it to `LOADERS` in the backend _and_ to `type=[...]` in `1_Upload.py`.
- **New page?** Put it in `frontend/pages/`. The number sets the sidebar order.

## API key

Every call except `/health` sends `X-API-Key` when `API_KEY` is set (#94). No key: no header, and the backend check is off, so local runs work as before. A key must be at least 32 characters, or the frontend won't start.

## Known issue

Uploading the same text twice gives back the first document's id, and the page shows the new filename. See [duplicate_uploads.md](duplicate_uploads.md).

## YouTube

If YouTube blocks the server you get a 503 and the page shows the backend's message. Wait a bit, don't spam the button.

## Try it

```bash
docker compose up --build
```

http://localhost:8501 → **Upload** a .txt or .pdf → **Ask** about it. Needs your keys in `.env`.
