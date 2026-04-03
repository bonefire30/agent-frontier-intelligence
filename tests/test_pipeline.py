"""
Tests for AFI Pipeline
"""

import pytest
from datetime import datetime


def test_afi_state_initialization():
    """Test AFIState can be initialized with required fields."""
    from pipeline.state import AFIState

    state = AFIState(
        topic="agent engineering",
        run_id="test-run"
    )
    assert state["topic"] == "agent engineering"
    assert state["run_id"] == "test-run"
    # With total=False TypedDict, optional fields may not exist unless explicitly set
    # We only verify the fields we explicitly set
    assert "status" not in state
    assert "collected_docs" not in state
    assert "normalized_docs" not in state
    assert "extracted_claims" not in state
    assert "frontier_topics" not in state
    assert "weekly_memo" not in state
    assert "error" not in state


def test_afi_state_partial_initialization():
    """Test AFIState can be initialized with only some fields."""
    from pipeline.state import AFIState

    state = AFIState(
        topic="agent engineering",
    )
    assert state["topic"] == "agent engineering"
    assert "run_id" not in state or state.get("run_id") == ""


def test_afi_state_full_initialization():
    """Test AFIState can be initialized with all fields."""
    from pipeline.state import AFIState

    docs = [
        {"doc_id": "doc1", "raw_content": "test content"}
    ]
    claims = [
        {"claim_id": "claim1", "content": "test claim"}
    ]
    topics = [
        {"topic": "test topic", "signal_score": 0.8}
    ]

    state = AFIState(
        topic="agent engineering",
        run_id="test-run",
        status="collected",
        collected_docs=docs,
        normalized_docs=docs,
        extracted_claims=claims,
        frontier_topics=topics,
        weekly_memo="# Weekly Memo",
        error=""
    )
    assert state["topic"] == "agent engineering"
    assert state["status"] == "collected"
    assert len(state["collected_docs"]) == 1
    assert len(state["extracted_claims"]) == 1
    assert len(state["frontier_topics"]) == 1


def test_create_workflow():
    """Test workflow creation and compilation."""
    from pipeline.workflow import create_workflow

    workflow = create_workflow()
    assert workflow is not None


def test_workflow_has_required_nodes():
    """Test that the workflow has all required nodes."""
    from pipeline.workflow import create_workflow

    workflow = create_workflow()

    # The compiled workflow should have nodes
    assert hasattr(workflow, 'nodes')

    # Check node names exist
    node_names = list(workflow.nodes.keys())
    assert "collect" in node_names
    assert "normalize" in node_names
    assert "extract" in node_names
    assert "analyze" in node_names
    assert "output" in node_names


def test_nodes_import():
    """Test that all nodes can be imported."""
    from pipeline.nodes import (
        collect_node,
        normalize_node,
        extract_node,
        analyze_node,
        output_node,
    )

    assert callable(collect_node)
    assert callable(normalize_node)
    assert callable(extract_node)
    assert callable(analyze_node)
    assert callable(output_node)


def test_collect_node_returns_correct_keys():
    """Test that collect_node returns the correct state keys."""
    from pipeline.nodes import collect_node
    from pipeline.state import AFIState

    initial_state: AFIState = {
        "topic": "test topic",
        "run_id": "test-123",
        "status": "",
        "collected_docs": [],
        "normalized_docs": [],
        "extracted_claims": [],
        "frontier_topics": [],
        "weekly_memo": "",
        "error": "",
    }

    # Skip if no GitHub token configured
    import os
    if not os.getenv("GITHUB_TOKEN", ""):
        pytest.skip("GITHUB_TOKEN not configured")

    result = collect_node(initial_state)
    assert "collected_docs" in result
    assert "status" in result
    assert result["status"] == "collected"


def test_normalize_node_with_docs():
    """Test normalize_node with sample documents."""
    from pipeline.nodes import normalize_node
    from pipeline.state import AFIState

    docs = [
        {"doc_id": "doc1", "raw_content": "unique content 1", "signal_score": 0.5},
        {"doc_id": "doc2", "raw_content": "unique content 2", "signal_score": 0.6},
    ]

    initial_state: AFIState = {
        "topic": "test",
        "run_id": "test-123",
        "status": "collected",
        "collected_docs": docs,
        "normalized_docs": [],
        "extracted_claims": [],
        "frontier_topics": [],
        "weekly_memo": "",
        "error": "",
    }

    result = normalize_node(initial_state)
    assert "normalized_docs" in result
    assert "status" in result
    assert result["status"] == "normalized"
    # Both docs should pass deduplication since they're unique
    assert len(result["normalized_docs"]) == 2


def test_normalize_node_removes_duplicates():
    """Test normalize_node removes exact duplicates."""
    from pipeline.nodes import normalize_node
    from pipeline.state import AFIState

    docs = [
        {"doc_id": "doc1", "raw_content": "same content", "signal_score": 0.5},
        {"doc_id": "doc2", "raw_content": "same content", "signal_score": 0.6},
    ]

    initial_state: AFIState = {
        "topic": "test",
        "run_id": "test-123",
        "status": "collected",
        "collected_docs": docs,
        "normalized_docs": [],
        "extracted_claims": [],
        "frontier_topics": [],
        "weekly_memo": "",
        "error": "",
    }

    result = normalize_node(initial_state)
    # Only one should remain (exact duplicate)
    assert len(result["normalized_docs"]) == 1


def test_analyze_node_with_docs():
    """Test analyze_node detects topics."""
    from pipeline.nodes import analyze_node
    from pipeline.state import AFIState

    docs = [
        {
            "doc_id": "doc1",
            "raw_content": "agent framework news",
            "topic_candidates": ["agent", "langchain"],
            "signal_score": 0.7
        },
        {
            "doc_id": "doc2",
            "raw_content": "agentic AI update",
            "topic_candidates": ["agent", "AI agent"],
            "signal_score": 0.8
        },
    ]

    initial_state: AFIState = {
        "topic": "test",
        "run_id": "test-123",
        "status": "normalized",
        "collected_docs": [],
        "normalized_docs": docs,
        "extracted_claims": [],
        "frontier_topics": [],
        "weekly_memo": "",
        "error": "",
    }

    result = analyze_node(initial_state)
    assert "frontier_topics" in result
    assert "status" in result
    assert result["status"] == "analyzed"
    # Should detect "agent" as a topic
    topic_names = [t["topic"] for t in result["frontier_topics"]]
    assert "agent" in topic_names


def test_output_node_generates_memo():
    """Test output_node generates weekly memo."""
    from pipeline.nodes import output_node
    from pipeline.state import AFIState

    topics = [
        {"topic": "agent", "signal_score": 1.5, "evidence_count": 2},
    ]

    initial_state: AFIState = {
        "topic": "test",
        "run_id": "test-123",
        "status": "analyzed",
        "collected_docs": [],
        "normalized_docs": [],
        "extracted_claims": [],
        "frontier_topics": topics,
        "weekly_memo": "",
        "error": "",
    }

    result = output_node(initial_state)
    assert "weekly_memo" in result
    assert "status" in result
    assert result["status"] == "completed"
    assert "Agent Frontier Weekly" in result["weekly_memo"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
