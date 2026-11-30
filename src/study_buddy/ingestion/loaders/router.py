# router.py, script to pick the right loader for uploaded file by its suffix
# Code: English
# Comments: English

"""
Loader router, called by ingest_file() in pipeline(Ticket #53)

Purpose: Looks at the files suffix and routes file to correct loader.
All loaders take the same params(filename + data) and returns Document.
Everything after the loaders stays the same.

Do we want functionality for a new filetype?
- Then we need a new loader script for that type + an added row in LOADERS constant.
"""

from pathlib import PurePath

from study_buddy.ingestion.loaders.pdf import load_pdf
from study_buddy.ingestion.loaders.text import load_text_file
from study_buddy.models import Document

# From a suffix -> loader.
LOADERS = {
    "txt": load_text_file,
    "md": load_text_file,
    "pdf": load_pdf,
}


def load_file(filename: str, data: bytes) -> Document:
    """
    Turn an uploaded file into a Document with the loader for its suffix.

    Raises ValueError if the suffix has no loader.
    POST /upload turns that into a 400 status code.
    """
    # find suffix, casefolds it(.MD -> .md)
    suffix = PurePath(filename).suffix.casefold().removeprefix(".")

    # returns None for unsupported suffixes.
    # unsupported filetypes requires new loader.
    loader = LOADERS.get(suffix)

    # unknown suffix, refuse and list projects supported filetypes.
    if loader is None:
        accepted_files = ", ".join(f".{name}" for name in sorted(LOADERS))
        raise ValueError(
            f"Can't load {filename}. Supported file types are: {accepted_files}."
        )
    return loader(filename, data)
