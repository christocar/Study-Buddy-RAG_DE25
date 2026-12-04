# Data lineage, the slim version

_Christoffer, Ticket #89_

How to follow one answer back to the file it came from. Nothing new is stored for this: the links already exist in `Answer.sources`, Postgres and LanceDB.

```text
answer
  └─ Source           chunk_id, filename, source_location       (Answer.sources)
      └─ chunks row   id = chunk_id, chunk_index, document_id   (Postgres)
          └─ documents row   filename, source_type, status, file_hash, created_at
              └─ the uploaded file   NOT stored, checked with file_hash
```

The vector in LanceDB has the same id as the chunk, so `chunk_id` also points to the vector the search found.

## The links

| From | To | Through |
|---|---|---|
| Answer | Source | `Answer.sources` lists the chunks the model used. The sources dropdown shows the filename and the place in the file. |
| Source | chunks row | `Source.chunk_id` is `chunks.id` in Postgres. |
| Source | vector | The same `chunk_id` is the vector's id in LanceDB. |
| chunks row | documents row | `chunks.document_id` is `documents.id`. |
| documents row | the file | `documents.file_hash` is the SHA-256 of the document's text. The file itself is never saved. |

`source_location` depends on the source:

| Source | `source_location` | Shown in the app as |
|---|---|---|
| PDF | `{"page": 3}` | `page 3` |
| YouTube | `{"second": 125}` | `2:05` |
| .txt, .md | `null` | nothing |

## Follow one answer, step by step

The example below is a real run against a local database.

**1. Ask.** The answer and its sources come back from `POST /ask`:

```bash
curl -s -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "Who prepared the version of the anthem used at Drury Lane?"}'
```

```text
"answer": "Thomas Arne prepared the version used at Drury Lane."
"sources": [{"chunk_id": 72, "filename": "god_save_the_king.txt", "source_location": null, ...}]
```

**2. The chunk and its document** in Postgres:

```bash
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -P pager=off -x -c "SELECT c.id AS chunk_id, c.chunk_index, c.source_location, d.id AS document_id, d.filename, d.source_type, d.status, d.file_hash, d.created_at FROM chunks AS c JOIN documents AS d ON d.id = c.document_id WHERE c.id = 72;"'
```

```text
chunk_id    | 72
chunk_index | 1
document_id | 4
filename    | god_save_the_king.txt
source_type | txt
file_hash   | ce8da557bbd4774a31ecd57fb6491fdbc28eb8429fd2df192c4b8d5d7e0dfbe6
```

**3. The vector** in LanceDB:

```bash
docker compose exec backend uv run --no-sync python -c "from study_buddy.storage.vector_store import get_vector_db, read_vector_ids; print(72 in read_vector_ids(get_vector_db()))"
```

`True` means the chunk is searchable.

**4. The file.** `/upload` reads the file, runs the pipeline and keeps nothing of the bytes. To check that a file on your computer is the source, load it with the same loader and hash its text:

```bash
uv run python -c "from pathlib import Path; from study_buddy.ingestion.loaders.router import load_file; from study_buddy.ingestion.pipeline import hash_document_text; p = Path('evals/god_save_the_king.txt'); print(hash_document_text(load_file(p.name, p.read_bytes())))"
```

The same hash as `documents.file_hash` means the same text. A renamed file with the same text gives the same hash; one changed word gives a new one.

## Good to know

- **`status` is `ready` or empty.** `ready` is written last, once both Postgres and LanceDB have the document (#56). Empty means the run did not finish, or the document was saved before #56 existed.
- **A duplicate upload does not repair the status.** Uploading the same text again returns the saved `document_id` (#55) and saves nothing, so an old document with an empty status stays empty.
- **Documents saved before #55 have no `file_hash`.** They cannot be checked against a file, and the duplicate check cannot find them.
- **`created_at` is in UTC.** The column is `TIMESTAMP` without a time zone, filled by Postgres with `now()`.
- **`char_count` is never written.** The column is in `sql/schema.sql` but not used yet.
- **YouTube has no file.** The filename is the video's title as a slug plus its video id, and the time in `source_location` points into the video.
- **Chunks without vectors, or vectors without chunks**, are found by the reconciliation command, see [reconciliation.md](reconciliation.md).