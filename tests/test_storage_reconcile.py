"""
Tests for the comparison of chunk ids.
Plain sets in, no database required
"""

from study_buddy.storage.reconcile import compare_chunk_ids


def test_same_ids_in_both_stores_gives_two_empty_lists():
    assert compare_chunk_ids({1, 2, 3}, {1, 2, 3}) == ([], [])


def test_chunk_without_vector_is_found():
    # Postgres saved chunk 3, then LanceDB failed
    assert compare_chunk_ids({1, 2, 3}, {1, 2}) == ([3], [])


def test_vector_without_chunk_is_found():
    assert compare_chunk_ids({1, 2}, {1, 2, 7}) == ([], [7])


def test_both_lists_are_sorted():
    # These sets iterate as [8, 1] and [16, 9], sorted() puts them in order
    assert compare_chunk_ids({8, 1, 2}, {2, 16, 9}) == ([1, 8], [9, 16])
