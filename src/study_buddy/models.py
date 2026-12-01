# models.py - Script för samlade pydantic models
# Kod: Engelska

"""
Our models and the shape that every track hands to the next.

Field names match our sql/schema.sql This way the same word means the same thing,
from the loader to Postgres and out to the sources dropdown menu in streamlit.

Only what we need right now: file_hash, error_message and char_count are not
included. status is only in DocumentInfo. It is "ready" once the document is saved
in both databases, otherwise None (Ticket #56).
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

DOCUMENT_STATUS = "ready"


# Class for the SECTIONS of our files
class Section(BaseModel):
    """
    One page, one section of a video or the whole .txt file
    """

    model_config = ConfigDict(extra="forbid")

    text: str
    # {"second": 125} for a video, {"page": 69} for a PDF or None for .txt and .md
    source_location: dict | None = None


# Class for DOCUMENTS (txt, pdf, md, youtube.. ...)
class Document(BaseModel):
    """
    What every loader hands to our chunker.
    """

    model_config = ConfigDict(extra="forbid")

    filename: str
    # Exact match so the loader lowercases our file suffixes(.pdf, .MD, .Txt etc)
    source_type: Literal["txt", "md", "pdf", "youtube"]
    sections: list[Section]


# Class for CHUNKS
class Chunk(BaseModel):
    """
    One piece of text after chunking BEFORE it is saved.

    chunk_index is the position in its document and starts at 0 in
    EVERY document. This is NOT the id in Postgres that the chunk gets when saved.
    """

    model_config = ConfigDict(extra="forbid")

    chunk_index: int
    content: str
    source_location: dict | None = None


# Class for our SOURCE
class Source(BaseModel):
    """
    Only ONE row in the sources dropdown.

    chunk_id is chunks.id in Postgres. The SAME id the vector has in LanceDB.
    """

    model_config = ConfigDict(extra="forbid")

    chunk_id: int
    filename: str
    source_location: dict | None = None
    content: str


# Class for ONE ROW in the documents list
class DocumentInfo(BaseModel):
    """
    One row in the list that GET /documents returns.

    This is NOT the same as Document. Document is what a loader hands to the
    chunker, so it carries the sections. A document that is already saved is
    only listed, so this has no sections, just what the list shows.

    Field names match the columns in sql/schema.sql, because read_documents()
    builds this straight from each row with class_row.
    """

    model_config = ConfigDict(extra="forbid")

    id: int
    filename: str
    source_type: Literal["txt", "md", "pdf", "youtube"]
    # None until #56 writes a status, so every old row is NULL
    status: Literal["processing", "ready", "failed"] | None = None
    created_at: datetime


# Class for our ANSWERS
class Answer(BaseModel):
    """
    What our POST /ask-endpoint returns.
    sources CAN be an empty list.
    """

    model_config = ConfigDict(extra="forbid")

    answer: str
    sources: list[Source]
