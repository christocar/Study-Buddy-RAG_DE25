# Reconciliation between Postgres and LanceDB

_Johnny, Ticket #88_

```text
reconcile()
  Postgres -> read_chunk_ids()   -> {1, 2, 3}
  LanceDB  -> read_vector_ids()  -> {1, 2, 9}
  compare_chunk_ids()            -> chunks without a vector: [3]
                                    vectors without a chunk: [9]
```

## Why it matters

Every chunk lives in two places. Postgres holds the text, and LanceDB holds the vector under the same chunk id. An answer needs both: the search finds the vector, and its chunk id leads to the text.

- **A chunk without a vector can never be found.** The text is saved, and no search reaches it. This happens when Postgres saved the chunks and then the LanceDB write failed.
- **A vector without a chunk leads nowhere.** The search finds it, `read_chunks_by_ids()` skips the id, and the answer gets fewer sources than the search found.
- **The link between the two stores has no guard of its own.** Inside Postgres, a foreign key refuses a chunk whose document does not exist. LanceDB has no foreign keys, and a key in one database cannot check rows in another. Reconciliation does that check.

## Data trust

Data trust means we can rely on what the stores hold: every saved chunk can be found, and every search hit can be shown with its text. Two empty lists from reconciliation are the proof.

It matters most before an eval run and before the demo. Hit rate and MRR count the chunks the search finds. With a chunk missing its vector, the numbers drop because of the store, and the eval reports it as a retrieval problem. Run reconciliation first, and the numbers measure retrieval.

## What it does

- Reads every chunk id in Postgres with `read_chunk_ids()` in `storage/postgres.py`.
- Reads every chunk id in LanceDB with `read_vector_ids()` in `storage/vector_store.py`.
- Compares the two sets with `compare_chunk_ids()` in `storage/reconcile.py` and prints two sorted lists.
- **Read-only.** It lists what it finds and changes nothing.

## Reading the output

```text
Chunks in Postgres WITHOUT a vector in LanceDB: []
Vectors in LanceDB WITHOUT a chunk in Postgres: []
```

- **Two empty lists:** the stores agree.
- **Ids in the first list:** chunks the search can never find. Usually an upload where the LanceDB write failed. That document keeps `status` as `null` in `GET /documents`, since only a complete upload is marked `ready`.
- **Ids in the second list:** vectors whose chunks are gone from Postgres, for example when only the Postgres volume was removed.

## Known issues

- **Removing leftovers is a separate step**, and nothing in the repo does it yet. Until then, `docker compose down -v` gives a clean start (it empties **both** Postgres and LanceDB).
- **A leftover keeps its hash.** After a failed LanceDB write the document keeps its `file_hash`, so the same text uploaded again counts as a duplicate and is not read in again. See `docs/duplicate_uploads.md`.
- **Run it inside the backend container.** In compose, LanceDB lives in the `lancedb_data` volume inside the backend. From your own terminal the command reads your local `data/lancedb` folder, and every chunk in Postgres shows up as missing a vector.
- **On a LanceDB folder without the table**, it creates the empty table, as the search does.

## Try it

1. `docker compose up -d --build`. The backend image copies `src` when it is built, so it needs a rebuild to get `reconcile.py`. The rebuild keeps both volumes.
2. Upload a file or a Youtube link on the Upload page, http://localhost:8501, or with `POST /upload` in Swagger UI, http://localhost:8000/docs
3. In Git Bash:

```bash
docker compose exec backend uv run --no-sync python -m study_buddy.storage.reconcile
```

My own(*Johnny*) run after two Youtube video uploads: 56 chunks in Postgres, 56 vectors in LanceDB, two empty lists.

The tests, in Git Bash:

```bash
# the comparison, with plain sets, no database needed
uv run pytest tests/storage/test_storage_reconcile.py -v

# the two readers, against the Postgres in compose and a temporary LanceDB folder
uv run --env-file .env pytest tests/storage/test_storage_postgres.py tests/storage/test_storage_vector_store.py -k "read_chunk_ids or read_vector_ids" -v
```
