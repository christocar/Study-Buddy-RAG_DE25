# reconcile.py
# Code: English
# Comments: English

"""
Reconciliation between Postgres and LanceDB
(Our SSOT Postgres(truth) and the derivative LanceDB)

Postgres has a foreign key(FK) from chunks to documents, LanceDB cannot have one
so this check is our referential integrity across the two databases.

Run it INSIDE the backend container, where LanceDB has its volume with:
docker compose exec backend uv run --no-sync python -m study_buddy.storage.reconcile

If not it will look for our LOCAL data/lancedb folder and wrong output.
"""

from study_buddy.storage.postgres import get_connection, read_chunk_ids
from study_buddy.storage.vector_store import get_vector_db, read_vector_ids


def compare_chunk_ids(
    postgres_ids: set[int], lancedb_ids: set[int]
) -> tuple[list[int], list[int]]:
    """
    Returns the chunk ids without a vector and the vector ids without a chunk.

    Both lists are sorted, so the report reads the same on every run.
    """
    # Saved in Postgres, missing in LanceDB - the case when LanceDB failed
    chunks_without_vector = sorted(postgres_ids - lancedb_ids)
    # Saved in LanceDB, missing in Postgres
    vectors_without_chunk = sorted(lancedb_ids - postgres_ids)
    return chunks_without_vector, vectors_without_chunk


def reconcile() -> tuple[list[int], list[int]]:
    """
    Reads the chunk ids from both stores(DBs) and compares them.
    Function changes nothing.
    """
    with get_connection() as conn:
        postgres_ids = read_chunk_ids(conn)
    lancedb_ids = read_vector_ids(get_vector_db())
    return compare_chunk_ids(postgres_ids, lancedb_ids)


# Entrypoint
if __name__ == "__main__":
    chunks_without_vector, vectors_without_chunk = reconcile()
    print(f"Chunks in Postgres WITHOUT a vector in LanceDB: {chunks_without_vector}")
    print(f"Vectors in LanceDB WITHOUT a chunk in Postgres: {vectors_without_chunk}")
