# tests for load_file() function in router.py script.
# Testing router load_file() only.
#
# Reaching correct loader,
# load_file() lowercases suffixes correctly,
# Unknown suffixes or NO suffix is refused.
#
# No files on disk required.

import pytest

from study_buddy.ingestion.loaders.router import load_file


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
