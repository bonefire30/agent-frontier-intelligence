"""
Tests for WeeklyMemoGenerator Module
"""

import pytest
from output.weekly_memo import WeeklyMemoGenerator


def test_memo_format():
    """Test that memo contains expected structure and content."""
    memo_gen = WeeklyMemoGenerator()
    memo = memo_gen.generate(
        topics=[{"topic": "agent", "signal_score": 0.9, "evidence_count": 5}],
        builder_updates=[{"entity": "Anthropic", "activity": "released Claude 4"}],
        insights=[{"insight": "Agents are evolving", "evidence": ["doc1", "doc2"]}]
    )
    assert "Agent Frontier" in memo
    assert "agent" in memo
    assert "Anthropic" in memo
    assert "released Claude 4" in memo
    assert "Agents are evolving" in memo


def test_memo_empty_inputs():
    """Test memo generation with empty inputs."""
    memo_gen = WeeklyMemoGenerator()
    memo = memo_gen.generate([], [], [])
    assert "Agent Frontier" in memo
    assert "Top Emerging Themes" in memo
    assert "Key Builder Updates" in memo
    assert "Evidence-Backed Insights" in memo


def test_memo_topics_with_key_people():
    """Test topic rendering with key people."""
    memo_gen = WeeklyMemoGenerator()
    memo = memo_gen.generate(
        topics=[{
            "topic": "agent",
            "signal_score": 0.9,
            "evidence_count": 5,
            "key_people": ["John", "Jane"]
        }],
        builder_updates=[],
        insights=[]
    )
    assert "agent" in memo
    assert "John" in memo
    assert "Jane" in memo


def test_memo_topics_with_description():
    """Test topic rendering with description."""
    memo_gen = WeeklyMemoGenerator()
    memo = memo_gen.generate(
        topics=[{
            "topic": "agent",
            "signal_score": 0.9,
            "evidence_count": 5,
            "description": "Multi-agent systems gaining traction"
        }],
        builder_updates=[],
        insights=[]
    )
    assert "agent" in memo
    assert "Multi-agent systems" in memo


def test_memo_multiple_topics():
    """Test memo with multiple topics."""
    memo_gen = WeeklyMemoGenerator()
    topics = [
        {"topic": "agent", "signal_score": 0.9, "evidence_count": 5},
        {"topic": "mcp", "signal_score": 0.8, "evidence_count": 3},
    ]
    memo = memo_gen.generate(topics, [], [])
    assert "agent" in memo
    assert "mcp" in memo


def test_memo_multiple_builder_updates():
    """Test memo with multiple builder updates."""
    memo_gen = WeeklyMemoGenerator()
    updates = [
        {"entity": "Anthropic", "activity": "released Claude 4"},
        {"entity": "OpenAI", "activity": "launched new API"},
    ]
    memo = memo_gen.generate([], updates, [])
    assert "Anthropic" in memo
    assert "OpenAI" in memo


def test_memo_insights_with_evidence():
    """Test insights with multiple evidence links."""
    memo_gen = WeeklyMemoGenerator()
    insights = [
        {"insight": "Agents are key", "evidence": ["link1", "link2", "link3"]}
    ]
    memo = memo_gen.generate([], [], insights)
    assert "Agents are key" in memo
    assert "link1" in memo
    assert "link2" in memo
    assert "link3" in memo


def test_memo_insights_without_evidence():
    """Test insights without evidence."""
    memo_gen = WeeklyMemoGenerator()
    insights = [
        {"insight": "Some insight"}
    ]
    memo = memo_gen.generate([], [], insights)
    assert "Some insight" in memo


def test_memo_weekly_summary_none_shows_fallback():
    """Test that weekly_summary=None shows fallback text."""
    memo_gen = WeeklyMemoGenerator()
    memo = memo_gen.generate(
        topics=[],
        builder_updates=[],
        insights=[],
        weekly_summary=None
    )
    # Should show fallback text for weekly summary
    assert memo_gen.FALLBACK_WEEKLY_SUMMARY in memo


def test_memo_recommended_reading_empty_shows_placeholder():
    """Test that recommended_reading=[] shows placeholder."""
    memo_gen = WeeklyMemoGenerator()
    memo = memo_gen.generate(
        topics=[],
        builder_updates=[],
        insights=[],
        recommended_reading=[]
    )
    # Should show placeholder for recommended reading
    assert memo_gen.FALLBACK_READING in memo


def test_memo_open_questions_empty_shows_placeholder():
    """Test that open_questions=[] shows placeholder."""
    memo_gen = WeeklyMemoGenerator()
    memo = memo_gen.generate(
        topics=[],
        builder_updates=[],
        insights=[],
        open_questions=[]
    )
    # Should show placeholder for open questions
    assert memo_gen.FALLBACK_QUESTIONS in memo


def test_memo_insights_empty_shows_fallback():
    """Test that insights=[] shows fallback text."""
    memo_gen = WeeklyMemoGenerator()
    memo = memo_gen.generate(
        topics=[],
        builder_updates=[],
        insights=[]
    )
    # Should show fallback for insights
    assert memo_gen.FALLBACK_INSIGHTS in memo


def test_memo_builder_updates_empty_shows_fallback():
    """Test that builder_updates=[] shows fallback text."""
    memo_gen = WeeklyMemoGenerator()
    memo = memo_gen.generate(
        topics=[],
        builder_updates=[],
        insights=[]
    )
    # Should show fallback for builder updates
    assert memo_gen.FALLBACK_BUILDER_UPDATES in memo


def test_memo_topics_empty_shows_fallback():
    """Test that topics=[] shows fallback text."""
    memo_gen = WeeklyMemoGenerator()
    memo = memo_gen.generate(
        topics=[],
        builder_updates=[],
        insights=[]
    )
    # Should show fallback for topics
    assert memo_gen.FALLBACK_TOPICS in memo


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
