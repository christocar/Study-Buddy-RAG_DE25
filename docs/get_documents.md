# Ticket #57: GET /documents

```mermaid
flowchart LR
    F["Documents list<br/>frontend #58"] -->|"GET /documents"| E["list_documents()<br/>api/documents.py"]
    E -->|"read_documents(conn)"| R["read_documents()<br/>storage/postgres.py"]
    R -->|"SELECT ... ORDER BY created_at DESC, id DESC"| T[("documents table")]
    R -->|"list of DocumentInfo"| E
    E -->|"JSON list, newest first"| F

    classDef mine fill:#f9a03f,stroke:#b35c00,color:#000
    class E,R mine
```

### Table of contents

1. [What it does](#1-what-it-does)
2. [What it depends on](#2-what-it-depends-on)
3. [The code](#3-the-code)
4. [The tests](#4-the-tests)
5. [Try it yourself](#5-try-it-yourself)

---

## 1. What it does

`GET /documents` answers one question: **which documents have been uploaded?** It returns a plain list, newest first:

```json
[
  {
    "id": 130,
    "filename": "report.pdf",
    "source_type": "pdf",
    "status": null,
    "created_at": "2026-11-30T12:21:03.513756"
  }
]
```

| Field | Comes from | Note |
|---|---|---|
| `id` | `documents.id` | Unique and growing, but with gaps (rolled-back test runs also use up numbers) |
| `filename` | `documents.filename` | |
| `source_type` | `documents.source_type` | `txt`, `md`, `pdf` or `youtube` |
| `status` | `documents.status` | `ready` when the document is saved in both Postgres and LanceDB (ticket #56), otherwise `null` |
| `created_at` | `documents.created_at` | No time zone. The database clock is UTC |

The endpoint is **thin**: no SQL in `api/`. The SQL lives in `storage/`, as the repo guide says.

---

## 2. What it depends on

```mermaid
flowchart TD
    M["api/main.py<br/>include_router(documents.router)"] --> D["api/documents.py"]
    D --> MO["models.py<br/>DocumentInfo"]
    D --> P["storage/postgres.py<br/>get_connection, read_documents"]
    P --> MO
    P --> S[("sql/schema.sql<br/>table documents")]
    FE["frontend #58"] -.->|"HTTP only"| D
    ST["#56 Document status"] -.->|"will write status"| S

    classDef mine fill:#f9a03f,stroke:#b35c00,color:#000
    class D,P,MO mine
```

| If you change... | ...then also check | Why |
|---|---|---|
| A column in `schema.sql` | `DocumentInfo` fields and the SELECT | The names must match, `class_row` builds the model from the column names |
| `Document.source_type` (a new loader, a new file type) | `DocumentInfo.source_type` | Both use the same `Literal`. A new type that is only in `Document` makes this endpoint fail with a 500 on that row |
| The status names in #56 | `DocumentInfo.status` | It is a `Literal`, so any other value in the table breaks the whole list |
| The names `get_connection` or `read_documents`, or how `api/documents.py` imports them | `tests/api/test_api_documents.py` | The tests swap exactly those two names with `monkeypatch` |
| The fields of the response | #58 (Indira) | The frontend builds against them |

Two rules from the repo guide still hold: `storage/` imports only from `models.py`, and the frontend never imports from the backend, it only calls the API over HTTP.

If you change the backend code, the Docker image must be rebuilt, otherwise the container still runs the old code:

```powershell
docker compose up -d --build backend
```

---

## 3. The code

### The model: `DocumentInfo` in `models.py`

```python
class DocumentInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    filename: str
    source_type: Literal["txt", "md", "pdf", "youtube"]
    status: Literal["processing", "ready", "failed"] | None = None
    created_at: datetime
```

- It is **not** `Document`. `Document` is what a loader hands to the chunker, and it carries the sections. A list row has no sections.
- `Literal[...]` means "only these exact words". Pydantic refuses anything else.
- `| None = None` is needed because every row has `status = NULL` until #56 exists.
- `datetime` is turned into ISO text by FastAPI when it builds the JSON. You write no conversion.

### The query: `read_documents()` in `storage/postgres.py`

```python
with conn.cursor(row_factory=class_row(DocumentInfo)) as cur:
    return cur.execute(
        "SELECT id, filename, source_type, status, created_at "
        "FROM documents "
        "ORDER BY created_at DESC, id DESC"
    ).fetchall()
```

| Part | What it does |
|---|---|
| `class_row(DocumentInfo)` | Builds one `DocumentInfo` per row. It matches column name to field name, so there is no manual loop |
| `ORDER BY created_at DESC` | Newest first |
| `, id DESC` | The **tie-break**. Two uploads in the same moment have the same `created_at`, and SQL promises no order for equal values. The higher id is the newer upload, so the order is the same every time |
| No `%s` | `%s` is for values that come from outside. This query has none |
| `fetchall()` | Pulls all rows into a Python list *before* the cursor closes |

### The endpoint: `list_documents()` in `api/documents.py`

```python
@router.get("/documents")
def list_documents() -> list[DocumentInfo]:
    with get_connection() as conn:
        return read_documents(conn)
```

- **Plain `def`, not `async def`.** psycopg blocks while it waits for Postgres. With `async def` one slow query would freeze the whole server. With a plain `def`, FastAPI runs each call in its own thread.
- **`-> list[DocumentInfo]`** is the response model. FastAPI checks the answer against it and shows the exact fields in `/docs`.
- **`with get_connection()`** closes the connection at the end. The caller owns the connection, `read_documents` only uses it.

---

## 4. The tests

| Test | Needs Postgres | Checks |
|---|---|---|
| T1 to T4 in `test_api_documents.py` | no | A list with the five fields, an empty list, `created_at` as ISO text and a missing status as `null`, the route is registered |
| T17 `newest_first` | yes | The order follows `created_at`, not the id |
| T18 `same_created_at_higher_id_first` | yes | The tie-break on `id` works |
| T19 `save_document_leaves_status_empty` | yes | A freshly saved document has no status. The pipeline sets `ready` later (#56) |
| T20 `result_fits_the_model` | yes | Every item is a `DocumentInfo` with the saved values |

How the API test works without a database: `monkeypatch.setattr(documents, "get_connection", ...)` replaces the name `get_connection` **inside `api/documents.py`** for the length of one test. The fake query returns rows chosen by the test. After the test, pytest puts the real functions back.

The storage tests save their own documents and keep only those (`read_saved`), because the local database can already hold other rows. They run in a transaction that is rolled back, so they leave nothing behind. CI has no Postgres, so they are skipped there.

---

## 5. Try it yourself

```powershell
uv run pytest tests/api/test_api_documents.py -v
```

```powershell
uv run --env-file .env pytest tests/storage/test_storage_postgres.py -v
```

Then in Swagger (`http://localhost:8000/docs`): upload a file with `POST /upload`, call `GET /documents`, and check that the new file is on top.

To see the tie-break matter, remove `, id DESC` from the query and run the storage tests again. T18 fails. Put it back afterwards.
