# postgres.py - Saves documents and chunks in Postgres, and reads chunks back
# Code: Help with Claude. I made sure I understand the logic behind this script.

"""
Everything that talks to Postgres lives in this file.

Ticket #26 adds save_document(), which is called by ingest_file() in
ingestion/pipeline.py (ticket #34). Ticket #27 adds read_chunks_by_ids(),
which Retrieval calls right after the LanceDB search.

This file imports only from study_buddy.models. storage/ never imports from
ingestion/ or qa/.
As agreed upon in meeting.
"""

import os

import psycopg
from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from study_buddy.models import DOCUMENT_STATUS, Chunk, Document, DocumentInfo, Source


def get_connection() -> psycopg.Connection:
    """
    Open a connection to Postgres with the POSTGRES_* values from the environment.

    The caller owns the connection. The easiest way to use it is a with block:

        with get_connection() as conn:
            ...

    When the block ends without an error, psycopg commits (saves for real).
    If there is an error, it rolls back (throws the changes away). Either way
    the connection is closed at the end.

    Adds read_documents(), which GET /documents (api/documents.py)
    calls to list the saved documents for the frontend.
    """
    return psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )


def save_document(
    conn: psycopg.Connection,
    document: Document,
    chunks: list[Chunk],
    file_hash: str | None = None,
) -> tuple[int, list[int]]:
    """
    Save a document and its chunks. Returns (document_id, chunk_ids), where
    chunk_ids are in chunk_index order: the first id belongs to chunk_index 0.

    The vectors in LanceDB are saved under these chunk_ids, so the pipeline
    (ingest_file, ticket #34) needs them.

    All or nothing: the INSERTs run inside one transaction. If one fails, the
    document row is undone too. On a fresh connection the block commits by
    itself when it ends without an error.

    Raises ValueError for an empty list: a document with no chunks has nothing
    to find later.

    file_hash is the SHA-256 of the entire documents text(ticket #55),
    ingest_document() always passes it. Defaults to None thats stored as
    NULL, this way the tests here can save the same text more than once.
    """
    if not chunks:
        raise ValueError(f"Cannot save '{document.filename}': no chunks.")

    # Sort first, so the ids come back in chunk_index order (0, 1, 2...)
    # even if the chunks were handed over in another order.
    ordered = sorted(chunks, key=lambda chunk: chunk.chunk_index)

    with conn.transaction():
        # Values go in as %s parameters, never into the SQL string with an f-string.
        document_id = conn.execute(
            "INSERT INTO documents (filename, source_type, file_hash) "
            "VALUES (%s, %s, %s) RETURNING id",
            (document.filename, document.source_type, file_hash),
        ).fetchone()[0]

        chunk_ids = []
        for chunk in ordered:
            # A Python dict must be wrapped in Jsonb. None must stay None,
            # so it becomes a real NULL and not the JSON value null.
            location = (
                Jsonb(chunk.source_location)
                if chunk.source_location is not None
                else None
            )
            chunk_id = conn.execute(
                "INSERT INTO chunks (document_id, chunk_index, content, source_location) "
                "VALUES (%s, %s, %s, %s) RETURNING id",
                (document_id, chunk.chunk_index, chunk.content, location),
            ).fetchone()[0]
            chunk_ids.append(chunk_id)

    return document_id, chunk_ids


# function for lookup of saved documents
# Added for ticket #55 - Johnny
def find_document_by_hash(conn: psycopg.Connection, file_hash: str) -> int | None:
    """
    Looks up a saved document by the hash of its text. Returns documents id or
    None when no saved document has that hash.

    Called by ingest_document() (ingestion/pipeline.py ticket #55) BEFORE
    chunking and embedding. This way, a duplicate upload costs no API call.
    """
    row = conn.execute(
        "SELECT id FROM documents WHERE file_hash = %s", (file_hash,)
    ).fetchone()
    # fetchone() returns None when no row matches, otherwise a tuple like (6,)
    return row[0] if row else None


# Function to mark a document as ready.
# Failed or documents with issues will receive NULL anyway.
def mark_document_ready(conn: psycopg.Connection, document_id: int) -> None:
    """
    Sets document status to 'ready'.

    Called by ingest_document() as the last step in pipeline when the
    document is saved in both Postgres and LanceDB. If a document
    never gets this far it will remain as NULL.
    """
    conn.execute(
        "UPDATE documents SET status = %s WHERE id = %s",
        (DOCUMENT_STATUS, document_id),
    )


def read_chunks_by_ids(conn: psycopg.Connection, chunk_ids: list[int]) -> list[Source]:
    """
    Read chunks back by id. Returns one Source per chunk, with the chunk's
    content and source_location and the filename of its document.

    Called by Retrieval, right after the LanceDB search. LanceDB gives the ids
    closest first, and the sources dropdown shows them in that order, so the
    result is in the SAME order as chunk_ids.

    An id that does not exist in Postgres is skipped, so the result can be
    shorter than chunk_ids. That can happen when LanceDB has a vector without a
    chunk (phase 3 reconciliation finds those). An id that is asked for twice
    comes back once, at its first place. An empty list gives an empty list.
    """
    if not chunk_ids:
        return []

    # filename lives in documents, not in chunks, so the two tables are joined.
    # ANY(%s) takes the whole list as one parameter. The AS names must match
    # the field names of Source, because class_row(Source) builds a Source
    # straight from each row. psycopg already turns JSONB into a dict and NULL
    # into None, which is what Source.source_location expects.
    with conn.cursor(row_factory=class_row(Source)) as cur:
        sources = cur.execute(
            "SELECT c.id AS chunk_id, d.filename, c.source_location, c.content "
            "FROM chunks AS c JOIN documents AS d ON d.id = c.document_id "
            "WHERE c.id = ANY(%s)",
            (chunk_ids,),
        ).fetchall()

    # SQL gives no promise about row order, so put the Sources back in the
    # order of chunk_ids. dict.fromkeys keeps the first place of each id.
    by_id = {source.chunk_id: source for source in sources}
    return [
        by_id[chunk_id] for chunk_id in dict.fromkeys(chunk_ids) if chunk_id in by_id
    ]


def read_documents(conn: psycopg.Connection) -> list[DocumentInfo]:
    """
    Read all saved documents, newest first. Returns one DocumentInfo per row.

    Called by GET /documents (api/documents.py, ticket #57), and the answer
    goes to the documents list in the frontend (ticket #58).

    No user input goes into this query, so it needs no %s parameters.
    An empty table gives an empty list.
    """
    # Two sort keys. Two uploads in the same second can get the same
    # created_at, and SQL promises no order for equal values. id DESC as a
    # second key makes the newest upload (the highest id) come first, every time.
    # The column names match the field names of DocumentInfo, so class_row
    # builds a DocumentInfo straight from each row. status is NULL in the
    # table until #56, and it becomes None here.
    with conn.cursor(row_factory=class_row(DocumentInfo)) as cur:
        return cur.execute(
            "SELECT id, filename, source_type, status, created_at "
            "FROM documents "
            "ORDER BY created_at DESC, id DESC"
        ).fetchall()


# Function to just read our id of every chunk, see docstring
def read_chunk_ids(conn: psycopg.Connection) -> set[int]:
    """
    Read the id of every chunk. An empty table gives an empty set.

    Called by the reconciliation (storage/reconcile.py, ticket #88), which
    compares these ids with the chunk ids in LanceDB.
    """
    rows = conn.execute("SELECT id FROM chunks").fetchall()
    # fetchall() returns a list of tuples like [(1,), (2,)]
    return {row[0] for row in rows}
