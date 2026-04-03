"""
Tests for Storage Module (DocStore, ClaimStore, TopicStore, MemoStore)
"""

import pytest
from datetime import datetime


def test_make_doc_id():
    """Test doc_id generation is deterministic."""
    from storage.doc_store import make_doc_id

    id1 = make_doc_id("github", "https://github.com/test/repo")
    id2 = make_doc_id("github", "https://github.com/test/repo")
    id3 = make_doc_id("twitter", "https://github.com/test/repo")

    assert id1 == id2
    assert id1 != id3
    assert len(id1) == 64  # SHA256 hex


def test_make_claim_id():
    """Test claim_id generation is deterministic."""
    from storage.claim_store import make_claim_id

    id1 = make_claim_id("doc1", "Anthropic", "released Claude 3")
    id2 = make_claim_id("doc1", "Anthropic", "released Claude 3")
    id3 = make_claim_id("doc1", "Microsoft", "released Claude 3")

    assert id1 == id2
    assert id1 != id3


def test_iso_week_id():
    """Test ISO week ID generation."""
    from storage.topic_store import iso_week_id
    from storage.memo_store import iso_week_id as memo_iso_week_id

    dt = datetime(2026, 4, 2)  # A Thursday
    assert iso_week_id(dt) == "2026-W14"
    assert memo_iso_week_id(dt) == "2026-W14"


def test_doc_store_save_and_get(tmp_path):
    """Test saving and retrieving a document."""
    from storage.doc_store import DocStore, make_doc_id
    from storage.db import init_db

    init_db()

    doc_id = make_doc_id("github", "https://github.com/test/repo")
    doc = {
        "doc_id": doc_id,
        "source_type": "github",
        "source_url": "https://github.com/test/repo",
        "raw_content": "Test release content",
        "signal_score": 0.8,
        "published_at": datetime.now(),
        "collected_at": datetime.now(),
    }

    saved_id = DocStore.save(doc)
    assert saved_id == doc_id

    retrieved = DocStore.get_by_id(doc_id)
    assert retrieved is not None
    assert retrieved["source_type"] == "github"
    assert retrieved["raw_content"] == "Test release content"
    assert retrieved["signal_score"] == 0.8


def test_doc_store_exists(tmp_path):
    """Test checking if a document exists."""
    from storage.doc_store import DocStore, make_doc_id
    from storage.db import init_db

    init_db()

    # Use unique URL to avoid conflicts
    import uuid
    unique_url = f"https://github.com/test/storage-exists-{uuid.uuid4().hex[:8]}"
    doc_id = make_doc_id("github", unique_url)
    assert DocStore.exists(doc_id) is False

    DocStore.save({
        "doc_id": doc_id,
        "source_type": "github",
        "source_url": unique_url,
        "raw_content": "content",
        "signal_score": 0.5,
    })
    assert DocStore.exists(doc_id) is True


def test_claim_store_save_and_get(tmp_path):
    """Test saving and retrieving claims."""
    from storage.claim_store import ClaimStore, make_claim_id
    from storage.doc_store import DocStore, make_doc_id
    from storage.db import init_db

    init_db()

    # Save a doc first (claims reference doc_id)
    doc_id = make_doc_id("github", "https://github.com/test/repo3")
    DocStore.save({
        "doc_id": doc_id,
        "source_type": "github",
        "source_url": "https://github.com/test/repo3",
        "raw_content": "content",
        "signal_score": 0.5,
    })

    claim_id = make_claim_id(doc_id, "Anthropic", "released Claude 3")
    claim = {
        "claim_id": claim_id,
        "doc_id": doc_id,
        "subject": "Anthropic",
        "predicate": "released",
        "content": "released Claude 3",
        "sentiment": "positive",
        "novelty": "new",
    }

    saved_id = ClaimStore.save(claim)
    assert saved_id == claim_id

    retrieved_claims = ClaimStore.get_by_doc_id(doc_id)
    assert len(retrieved_claims) == 1
    assert retrieved_claims[0]["subject"] == "Anthropic"
    assert retrieved_claims[0]["sentiment"] == "positive"


def test_claim_store_search(tmp_path):
    """Test searching claims by keyword."""
    from storage.claim_store import ClaimStore
    from storage.doc_store import DocStore, make_doc_id
    from storage.db import init_db

    init_db()

    doc_id = make_doc_id("github", "https://github.com/test/repo4")
    DocStore.save({
        "doc_id": doc_id,
        "source_type": "github",
        "source_url": "https://github.com/test/repo4",
        "raw_content": "content",
        "signal_score": 0.5,
    })

    ClaimStore.save({
        "doc_id": doc_id,
        "subject": "Anthropic",
        "predicate": "released",
        "content": "Anthropic released Claude 3 with reasoning",
        "sentiment": "positive",
        "novelty": "new",
    })

    results = ClaimStore.search("Anthropic", limit=10)
    assert len(results) >= 1
    assert any(r["subject"] == "Anthropic" for r in results)

    results2 = ClaimStore.search("reasoning", limit=10)
    assert len(results2) >= 1


def test_topic_store_save_and_load(tmp_path):
    """Test saving and loading weekly topics."""
    from storage.topic_store import TopicStore
    from storage.db import init_db

    init_db()

    topics = [
        {"topic": "agent", "signal_score": 1.5, "claims_count": 10},
        {"topic": "mcp", "signal_score": 1.2, "claims_count": 7},
    ]

    # Use a far-future week_id to avoid conflicts with real pipeline data
    saved = TopicStore.save(topics, week_id="2099-W01")
    assert saved == ["agent", "mcp"]

    loaded = TopicStore.load_week("2099-W01")
    assert len(loaded) == 2
    topics_by_name = {t["topic"]: t for t in loaded}
    assert topics_by_name["agent"]["signal_score"] == 1.5
    assert topics_by_name["mcp"]["claims_count"] == 7


def test_memo_store_save_and_load(tmp_path):
    """Test saving and loading weekly memos."""
    from storage.memo_store import MemoStore
    from storage.db import init_db

    init_db()

    # Use far-future week_ids to avoid conflicts with real pipeline data
    MemoStore.save(
        week_id="2099-W02",
        memo_content="Full memo text here",
        summary="A summary",
        topic_briefs=[{"topic": "agent", "summary": "Agent topics"}],
        deep_analysis=[{"topic": "mcp", "analysis": "MCP analysis"}],
    )

    loaded = MemoStore.load("2099-W02")
    assert loaded is not None
    assert loaded["summary"] == "A summary"
    assert len(loaded["topic_briefs"]) == 1
    assert loaded["topic_briefs"][0]["topic"] == "agent"


def test_memo_store_upsert(tmp_path):
    """Test that saving to the same week updates, not duplicates."""
    from storage.memo_store import MemoStore
    from storage.db import init_db

    init_db()

    MemoStore.save(
        week_id="2099-W03",
        memo_content="Original content",
        summary="Original",
    )

    MemoStore.save(
        week_id="2099-W03",
        memo_content="Updated content",
        summary="Updated",
    )

    loaded = MemoStore.load("2099-W03")
    assert loaded["summary"] == "Updated"
    assert loaded["memo_content"] == "Updated content"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
