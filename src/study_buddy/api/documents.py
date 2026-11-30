from fastapi import APIRouter

from study_buddy.models import DocumentInfo
from study_buddy.storage.postgres import get_connection, read_documents

router = APIRouter(tags=["documents"])


# plain def, not async: psycopg blocks while it waits for Postgres, so FastAPI
# runs this in a thread of its own (same as /upload)
@router.get("/documents")
def list_documents() -> list[DocumentInfo]:
    # the endpoint is thin: open a connection, ask storage, send the answer back.
    # the with block closes the connection at the end
    with get_connection() as conn:
        return read_documents(conn)
