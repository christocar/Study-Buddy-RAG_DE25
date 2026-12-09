# tests for load_pdf() in loaders/pdf.py.
# Testing the PDF loader only: pages, page numbers and the refusals.
#
# One real PDF is used (tests/data/sample.pdf, 3 pages). The odd cases
# (scan, password, not a PDF) are built inside the tests, so no extra files.
#
# No Postgres, no LanceDB and no API key required.

import io
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from study_buddy.ingestion.chunker import chunk_document
from study_buddy.ingestion.loaders.pdf import load_pdf

SAMPLE = Path(__file__).parent.parent / "data" / "sample.pdf"


@pytest.fixture
def sample_bytes():
    return SAMPLE.read_bytes()


def to_bytes(writer: PdfWriter) -> bytes:
    """Write a PdfWriter to bytes, the same shape POST /upload hands over."""
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


# One Document, one Section per page
def test_one_section_per_page(sample_bytes):
    document = load_pdf("sample.pdf", sample_bytes)

    assert document.filename == "sample.pdf"
    assert document.source_type == "pdf"
    assert len(document.sections) == 3


# Pages are counted from 1, not from 0
def test_page_numbers_start_at_one(sample_bytes):
    document = load_pdf("sample.pdf", sample_bytes)

    locations = [section.source_location for section in document.sections]
    assert locations == [{"page": 1}, {"page": 2}, {"page": 3}]


# Each page holds its own text
def test_each_section_has_its_own_text(sample_bytes):
    document = load_pdf("sample.pdf", sample_bytes)

    assert "Primary keys" in document.sections[0].text
    assert "Foreign keys" in document.sections[1].text
    assert "Vector search" in document.sections[2].text


# A page with no text is skipped, but the numbers do not shift
def test_empty_page_is_skipped_and_numbers_stay(sample_bytes):
    reader = PdfReader(io.BytesIO(sample_bytes))
    writer = PdfWriter()
    writer.add_page(reader.pages[0])  # page 1: text
    writer.add_blank_page(200, 200)  # page 2: no text
    writer.add_page(reader.pages[1])  # page 3: text

    document = load_pdf("gap.pdf", to_bytes(writer))

    assert [s.source_location for s in document.sections] == [{"page": 1}, {"page": 3}]
    assert "Foreign keys" in document.sections[1].text


# No text on any page, like a scan: refused with the reason
def test_pdf_without_text_is_refused():
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.add_blank_page(200, 200)

    with pytest.raises(ValueError, match="no text found"):
        load_pdf("scan.pdf", to_bytes(writer))


# Not a PDF and an empty file give ValueError, not a pypdf error
@pytest.mark.parametrize("data", [b"not a pdf", b""])
def test_unreadable_bytes_are_refused(data):
    with pytest.raises(ValueError, match="not a valid PDF"):
        load_pdf("broken.pdf", data)


# A PDF that is cut off halfway is refused too
def test_cut_off_pdf_is_refused(sample_bytes):
    with pytest.raises(ValueError, match="not a valid PDF"):
        load_pdf("cut.pdf", sample_bytes[: len(sample_bytes) // 2])


# A password protected PDF is refused with a clear reason
def test_password_protected_pdf_is_refused():
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.encrypt("secret")

    with pytest.raises(ValueError, match="password"):
        load_pdf("locked.pdf", to_bytes(writer))


# The page number travels through the chunker to every chunk
def test_chunks_keep_the_page_number(sample_bytes):
    document = load_pdf("sample.pdf", sample_bytes)

    chunks = chunk_document(document)

    assert [chunk.source_location for chunk in chunks] == [
        {"page": 1},
        {"page": 2},
        {"page": 3},
    ]
