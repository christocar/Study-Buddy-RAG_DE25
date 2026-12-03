# reconcile.py
# Code: English
# Comments: English

"""
Reconciliation between Postgres and LanceDB
(Our SSOT Postgres(truth) and the derivative LanceDB)

Postgres has a foreign key(FK) from chunks to documents, LanceDB cannot have one
so this check is our referential integrity across the two databases.
"""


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
