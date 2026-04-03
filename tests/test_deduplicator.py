"""
Tests for Deduplicator Module
"""

import pytest
from normalization.deduplicator import Deduplicator


def test_exact_deduplication():
    """Test that exact duplicates based on raw_content are removed."""
    docs = [
        {"doc_id": "1", "raw_content": "Same content"},
        {"doc_id": "2", "raw_content": "Same content"},
        {"doc_id": "3", "raw_content": "Different"},
    ]
    dedup = Deduplicator()
    result = dedup.deduplicate(docs)
    assert len(result) == 2
    assert result[0]["doc_id"] == "1"
    assert result[1]["doc_id"] == "3"


def test_near_duplicate_detection():
    """Test that near-duplicates are detected and removed."""
    docs = [
        {"doc_id": "1", "raw_content": "I built an agent that uses tools."},
        {"doc_id": "2", "raw_content": "I built an agent which uses tools."},  # near-duplicate
    ]
    dedup = Deduplicator(similarity_threshold=0.85)
    result = dedup.deduplicate(docs)
    assert len(result) == 1


def test_no_false_positives():
    """Test that genuinely different content is not marked as duplicates."""
    docs = [
        {"doc_id": "1", "raw_content": "I built an agent."},
        {"doc_id": "2", "raw_content": "I deployed a server."},  # Different content
    ]
    dedup = Deduplicator()
    result = dedup.deduplicate(docs)
    assert len(result) == 2


def test_empty_list():
    """Test deduplication of empty list."""
    dedup = Deduplicator()
    result = dedup.deduplicate([])
    assert result == []


def test_single_document():
    """Test deduplication with single document."""
    docs = [{"doc_id": "1", "raw_content": "Single content"}]
    dedup = Deduplicator()
    result = dedup.deduplicate(docs)
    assert len(result) == 1


def test_all_exact_duplicates():
    """Test that all exact duplicates are reduced to one."""
    docs = [
        {"doc_id": "1", "raw_content": "Same"},
        {"doc_id": "2", "raw_content": "Same"},
        {"doc_id": "3", "raw_content": "Same"},
    ]
    dedup = Deduplicator()
    result = dedup.deduplicate(docs)
    assert len(result) == 1


def test_multiple_near_duplicates():
    """Test handling of multiple near-duplicates."""
    docs = [
        {"doc_id": "1", "raw_content": "The quick brown fox jumps."},
        {"doc_id": "2", "raw_content": "The quick brown fox jumps over."},  # near-dup
        {"doc_id": "3", "raw_content": "The slow red dog walks."},  # different
    ]
    dedup = Deduplicator(similarity_threshold=0.5)
    result = dedup.deduplicate(docs)
    assert len(result) == 2


def test_custom_similarity_threshold():
    """Test that custom threshold affects near-duplicate detection."""
    # These sentences have meaningful content words that differ:
    # "tools" vs "apis" after stop word removal gives Jaccard ~0.6
    docs = [
        {"doc_id": "1", "raw_content": "I built an agent that uses tools."},
        {"doc_id": "2", "raw_content": "I built an agent which uses apis."},
    ]
    # High threshold - should keep both (0.6 < 0.99)
    dedup_high = Deduplicator(similarity_threshold=0.99)
    result_high = dedup_high.deduplicate(docs)
    assert len(result_high) == 2

    # Lower threshold - should dedup (0.6 >= 0.5)
    dedup_low = Deduplicator(similarity_threshold=0.5)
    result_low = dedup_low.deduplicate(docs)
    assert len(result_low) == 1


def test_preserve_first_occurrence():
    """Test that first occurrence is preserved when deduplicating."""
    docs = [
        {"doc_id": "3", "raw_content": "Original"},
        {"doc_id": "1", "raw_content": "Same content"},
        {"doc_id": "2", "raw_content": "Same content"},
    ]
    dedup = Deduplicator()
    result = dedup.deduplicate(docs)
    assert len(result) == 2
    assert result[0]["doc_id"] == "3"  # First occurrence preserved


def test_case_insensitivity():
    """Test that near-duplicate detection is case insensitive."""
    docs = [
        {"doc_id": "1", "raw_content": "HELLO WORLD"},
        {"doc_id": "2", "raw_content": "hello world"},
    ]
    dedup = Deduplicator(similarity_threshold=0.85)
    result = dedup.deduplicate(docs)
    assert len(result) == 1


def test_similarity_score():
    """Test the _compute_similarity method directly."""
    dedup = Deduplicator()

    # Identical content
    score1 = dedup._compute_similarity("hello world", "hello world")
    assert score1 == 1.0

    # Partial overlap (brown vs lazy is the key difference)
    # After stop word removal: {"quick", "brown", "fox"} vs {"quick", "lazy", "dog"}
    # Intersection: {"quick"} = 1, Union: 5, Jaccard = 0.2
    score2 = dedup._compute_similarity("the quick brown fox", "the quick lazy dog")
    assert 0.15 <= score2 <= 0.25

    # No overlap
    score3 = dedup._compute_similarity("hello", "world")
    assert score3 == 0.0

    # Empty strings
    score4 = dedup._compute_similarity("", "")
    assert score4 == 0.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
