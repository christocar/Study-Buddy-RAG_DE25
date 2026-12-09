# tests for load_file() function in router.py script.
# Testing router load_file() only.
#
# Reaching correct loader,
# load_file() lowercases suffixes correctly,
# Unknown suffixes or NO suffix is refused.
#
# No files on disk required.

from pathlib import Path

import pytest

from study_buddy.ingestion.loaders.router import load_file

SAMPLE_PDF = Path(__file__).parent.parent / "data" / "sample.pdf"


# Test to make sure correct loaders are being reached
@pytest.mark.parametrize(
    "filename, expected",
    [("notes-for-world-dominance.txt", "txt"), ("ragbit.md", "md")],
)
def test_txt_md_reach_next_loader(filename, expected):
    docs = load_file(filename, b"B for BYTES")

    assert docs.source_type == expected
    assert docs.sections[0].text == "B for BYTES"


# Router casefolds(lowers) the suffix before lookup
def test_suffix_letter_case():
    docs = load_file("NOTES-FOR-WORLD-DOMINANCE.MD", b"Bytes")

    assert docs.source_type == "md"


# Unknown suffix, or no suffix gets refused + lists what we accept.
@pytest.mark.parametrize("filename", ["blanc-de-hotot.png", "README"])
def test_unknown_suffix_is_refused(filename):
    with pytest.raises(ValueError, match=r"Supported file types are: .*\.md.*\.txt"):
        load_file(filename, b"Bytes")


# A .pdf reaches the PDF loader, also when the suffix is in capitals
def test_pdf_reaches_pdf_loader():
    docs = load_file("LECTURE-NOTES.PDF", SAMPLE_PDF.read_bytes())

    assert docs.source_type == "pdf"
    assert docs.sections[0].source_location == {"page": 1}


# The refusal now lists .pdf next to .md and .txt
def test_refusal_lists_pdf():
    with pytest.raises(
        ValueError, match=r"Supported file types are: .*\.md.*\.pdf.*\.txt"
    ):
        load_file("blanc-de-hotot.png", b"Bytes")
