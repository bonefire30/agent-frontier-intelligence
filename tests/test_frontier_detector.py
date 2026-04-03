"""
Tests for FrontierTopicDetector Module
"""

import pytest
from analysis.frontier_detector import FrontierTopicDetector


def test_detect_frontier_topics():
    """Test basic frontier topic detection."""
    docs = [
        {"doc_id": "1", "topic_candidates": ["agent", "tool-use"], "signal_score": 0.9},
        {"doc_id": "2", "topic_candidates": ["agent", "mcp"], "signal_score": 0.8},
        {"doc_id": "3", "topic_candidates": ["old-topic"], "signal_score": 0.3},
    ]
    detector = FrontierTopicDetector()
    topics = detector.detect(docs, top_n=2)
    assert len(topics) == 2
    assert topics[0]["topic"] in ["agent", "tool-use", "mcp"]
    # agent should be top since it appears in 2 docs with high signal
    assert topics[0]["topic"] == "agent"
    assert topics[0]["evidence_count"] == 2
    assert topics[0]["signal_score"] == pytest.approx(1.7)  # 0.9 + 0.8


def test_empty_docs():
    """Test detection with empty docs list."""
    detector = FrontierTopicDetector()
    topics = detector.detect([])
    assert topics == []


def test_single_doc():
    """Test detection with single document."""
    docs = [
        {"doc_id": "1", "topic_candidates": ["ai-agent", "reasoning"], "signal_score": 0.9}
    ]
    detector = FrontierTopicDetector()
    topics = detector.detect(docs)
    assert len(topics) == 2
    assert topics[0]["topic"] == "ai-agent"
    assert topics[0]["evidence_count"] == 1


def test_signal_score_weighting():
    """Test that signal scores properly weight topic aggregation."""
    docs = [
        {"doc_id": "1", "topic_candidates": ["frontier"], "signal_score": 1.0},
        {"doc_id": "2", "topic_candidates": ["frontier"], "signal_score": 0.1},
    ]
    detector = FrontierTopicDetector()
    topics = detector.detect(docs)
    assert len(topics) == 1
    assert topics[0]["topic"] == "frontier"
    assert topics[0]["signal_score"] == pytest.approx(1.1)  # 1.0 + 0.1


def test_missing_signal_score_uses_default():
    """Test that missing signal_score defaults to 0.5."""
    docs = [
        {"doc_id": "1", "topic_candidates": ["topic-a"]},
        {"doc_id": "2", "topic_candidates": ["topic-a"], "signal_score": 0.8},
    ]
    detector = FrontierTopicDetector()
    topics = detector.detect(docs)
    assert len(topics) == 1
    assert topics[0]["signal_score"] == pytest.approx(1.3)  # 0.5 + 0.8


def test_min_signal_score_filter():
    """Test that min_signal_score filters low-scoring topics."""
    docs = [
        {"doc_id": "1", "topic_candidates": ["low-signal"], "signal_score": 0.3},
        {"doc_id": "2", "topic_candidates": ["high-signal"], "signal_score": 0.8},
    ]
    detector = FrontierTopicDetector(min_signal_score=0.5)
    topics = detector.detect(docs)
    assert len(topics) == 1
    assert topics[0]["topic"] == "high-signal"


def test_top_n_limit():
    """Test that top_n properly limits results."""
    docs = [
        {"doc_id": str(i), "topic_candidates": [f"topic-{i}"], "signal_score": 0.9}
        for i in range(5)
    ]
    detector = FrontierTopicDetector()
    topics = detector.detect(docs, top_n=3)
    assert len(topics) == 3


def test_evidence_docs_tracking():
    """Test that evidence_docs correctly tracks doc_ids."""
    docs = [
        {"doc_id": "a", "topic_candidates": ["shared-topic"], "signal_score": 0.9},
        {"doc_id": "b", "topic_candidates": ["shared-topic"], "signal_score": 0.8},
        {"doc_id": "c", "topic_candidates": ["unique-topic"], "signal_score": 0.7},
    ]
    detector = FrontierTopicDetector()
    topics = detector.detect(docs)
    shared = next(t for t in topics if t["topic"] == "shared-topic")
    unique = next(t for t in topics if t["topic"] == "unique-topic")
    assert set(shared["evidence_docs"]) == {"a", "b"}
    assert unique["evidence_docs"] == ["c"]


def test_no_topic_candidates():
    """Test handling of docs with no topic_candidates."""
    docs = [
        {"doc_id": "1", "topic_candidates": [], "signal_score": 0.9},
        {"doc_id": "2", "signal_score": 0.8},  # missing topic_candidates key
    ]
    detector = FrontierTopicDetector()
    topics = detector.detect(docs)
    assert topics == []


def test_multiple_docs_same_topic():
    """Test aggregation across multiple docs for same topic."""
    docs = [
        {"doc_id": str(i), "topic_candidates": ["agent"], "signal_score": 0.5}
        for i in range(4)
    ]
    detector = FrontierTopicDetector()
    topics = detector.detect(docs)
    assert len(topics) == 1
    assert topics[0]["topic"] == "agent"
    assert topics[0]["signal_score"] == pytest.approx(2.0)  # 4 * 0.5
    assert topics[0]["evidence_count"] == 4


if __name__ == "__main__":
    pytest.main([__file__, "-v"])