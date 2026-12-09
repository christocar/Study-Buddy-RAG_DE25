# Duplicate uploads

_Johnny, Ticket #55_

```text
ingest_document(document)
  hash the text   → SHA-256 of all sections joined → file_hash
  hash saved?     → yes: return that document's id and stop
                  → no:  chunk → embed → save_document(..., file_hash) → LanceDB
```

## What a duplicate upload does

- **The same text again gives back the id of the saved document.** Nothing new reaches Postgres or LanceDB, and the embedding API is never called.
- **Files and YouTube share the check.** Both go through `ingest_document`, so the same video twice is one document too.
- **The filename plays no part.** `notes.txt` and `renamed.md` with the same text are one document. Windows and Unix line endings give the same text, since the text loader turns `\r\n` into `\n` before the hash.
- **A changed text is a new document.** One edited word gives a new hash, and the old version stays.

## `file_hash`

The column in `documents` holds the SHA-256 of the document's **text**: all sections joined with `\n`, as 64 hex characters. The name comes from the first ERD and stays.

- `hash_document_text(document)` in `ingestion/pipeline.py` makes the hash.
- `find_document_by_hash(conn, file_hash)` in `storage/postgres.py` returns the saved document's id, or `None`.
- `save_document(conn, document, chunks, file_hash)` writes it. Left out, it is `NULL`, which the storage tests use to save the same text more than once.
- `UNIQUE` on the column is the last guard. Two uploads of the same text at the same moment can both pass the lookup, and Postgres refuses the second one.

## The response

`POST /upload` and `POST /youtube` answer as before, with `200`. On a duplicate, `document_id` is the saved document's id and `filename` is the name in the new request:

```json
{"document_id": 69, "filename": "renamed.md"}
```

The Upload page then says *Uploaded **renamed.md** (document id 69)*, and the documents list still shows `notes.txt`. What the page should say on a duplicate is a group decision.

## Known issues

- **Documents saved before #55 have no hash**, so the check never finds them. Reset with `docker compose down -v` (it empties both Postgres and LanceDB).
- **A file that starts with a BOM** (an invisible marker some editors put first) has one more character than the same file without it, so it becomes a second document.
- **Two uploads of the same text at the same moment:** the first is saved, the second gets a `500`.

## Try it

**Swagger UI**, works on every machine: http://localhost:8000/docs -> `POST /upload` -> **Try it out** -> choose a file -> **Execute**. Execute again with the same file, then with a renamed copy. All three answers have the same `document_id`, and `GET /documents` lists the file once.

The tests, in Git Bash:

```bash
# pipeline, with fakes, no database needed
uv run pytest tests/ingestion/test_ingestion_pipeline.py -k "same_txt or duplicate or different_text" -v

# storage, against the Postgres in compose
uv run --env-file .env pytest tests/storage/test_storage_postgres.py -k hash -v
```
