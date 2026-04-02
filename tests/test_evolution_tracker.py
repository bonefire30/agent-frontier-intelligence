"""
Tests for EvolutionTracker Module
"""

import pytest
from analysis.evolution_tracker import EvolutionTracker


class TestTrackTopicEvolution:
    """Tests for track_topic_evolution method."""

    def test_empty_current_topics(self):
        """Test with empty current topics."""
        tracker = EvolutionTracker()
        result = tracker.track_topic_evolution([])
        assert result["emerging"] == []
        assert result["trending_up"] == []
        assert result["trending_down"] == []
        assert result["stable"] == []
        assert result["trending_direction"] == "stable"

    def test_emerging_topics(self):
        """Test detection of new/emerging topics."""
        tracker = EvolutionTracker()
        current = [
            {"topic": "agent", "signal_score": 1.5},
            {"topic": "mcp", "signal_score": 1.0},
        ]
        previous = [
            {"topic": "agent", "signal_score": 1.2},
        ]
        result = tracker.track_topic_evolution(current, previous)
        assert len(result["emerging"]) == 1
        assert result["emerging"][0]["topic"] == "mcp"
        assert len(result["trending_up"]) == 1
        assert result["trending_up"][0]["topic"] == "agent"

    def test_trending_up(self):
        """Test detection of trending up topics (>20% increase)."""
        tracker = EvolutionTracker()
        current = [
            {"topic": "agent", "signal_score": 1.2},
        ]
        previous = [
            {"topic": "agent", "signal_score": 0.8},
        ]
        result = tracker.track_topic_evolution(current, previous)
        assert len(result["trending_up"]) == 1
        assert result["trending_up"][0]["topic"] == "agent"

    def test_trending_down(self):
        """Test detection of trending down topics (>20% decrease)."""
        tracker = EvolutionTracker()
        current = [
            {"topic": "old-topic", "signal_score": 0.5},
        ]
        previous = [
            {"topic": "old-topic", "signal_score": 1.0},
        ]
        result = tracker.track_topic_evolution(current, previous)
        assert len(result["trending_down"]) == 1
        assert result["trending_down"][0]["topic"] == "old-topic"

    def test_stable_topics(self):
        """Test detection of stable topics (within 20% change)."""
        tracker = EvolutionTracker()
        current = [
            {"topic": "stable-topic", "signal_score": 1.0},
        ]
        previous = [
            {"topic": "stable-topic", "signal_score": 0.95},
        ]
        result = tracker.track_topic_evolution(current, previous)
        assert len(result["stable"]) == 1
        assert result["stable"][0]["topic"] == "stable-topic"

    def test_trending_direction_increasing(self):
        """Test trending_direction is 'increasing' when more up than down."""
        tracker = EvolutionTracker()
        current = [
            {"topic": "topic-a", "signal_score": 1.5},
            {"topic": "topic-b", "signal_score": 1.5},
            {"topic": "topic-c", "signal_score": 0.5},
        ]
        previous = [
            {"topic": "topic-a", "signal_score": 0.8},
            {"topic": "topic-b", "signal_score": 0.8},
            {"topic": "topic-c", "signal_score": 1.0},
        ]
        result = tracker.track_topic_evolution(current, previous)
        assert result["trending_direction"] == "increasing"

    def test_trending_direction_decreasing(self):
        """Test trending_direction is 'decreasing' when more down than up."""
        tracker = EvolutionTracker()
        current = [
            {"topic": "topic-a", "signal_score": 0.5},
            {"topic": "topic-b", "signal_score": 0.5},
            {"topic": "topic-c", "signal_score": 1.5},
        ]
        previous = [
            {"topic": "topic-a", "signal_score": 1.0},
            {"topic": "topic-b", "signal_score": 1.0},
            {"topic": "topic-c", "signal_score": 1.0},
        ]
        result = tracker.track_topic_evolution(current, previous)
        assert result["trending_direction"] == "decreasing"

    def test_no_previous_topics(self):
        """Test when previous_topics is None (all are emerging)."""
        tracker = EvolutionTracker()
        current = [
            {"topic": "new-topic", "signal_score": 1.5},
        ]
        result = tracker.track_topic_evolution(current, None)
        assert len(result["emerging"]) == 1
        assert result["emerging"][0]["topic"] == "new-topic"


class TestGenerateTopicInsights:
    """Tests for generate_topic_insights method."""

    def test_empty_topics(self):
        """Test with empty topics."""
        tracker = EvolutionTracker()
        insights = tracker.generate_topic_insights([], [])
        assert insights == []

    def test_generates_insights_for_topics(self):
        """Test that insights are generated for topics."""
        tracker = EvolutionTracker()
        topics = [
            {"topic": "LangChain", "signal_score": 1.5, "evidence_count": 5, "evidence_docs": ["d1", "d2"]},
            {"topic": "MCP", "signal_score": 0.8, "evidence_count": 3, "evidence_docs": ["d3"]},
        ]
        insights = tracker.generate_topic_insights(topics)
        assert len(insights) == 2
        assert insights[0]["topic"] == "LangChain"
        assert insights[0]["significance"] == "medium"
        assert "insight" in insights[0]
        assert "evidence" in insights[0]

    def test_high_significance_threshold(self):
        """Test high significance for high signal scores."""
        tracker = EvolutionTracker()
        topics = [
            {"topic": "big-topic", "signal_score": 2.5, "evidence_count": 10, "evidence_docs": []},
        ]
        insights = tracker.generate_topic_insights(topics)
        assert insights[0]["significance"] == "high"

    def test_claims_linked_to_evidence(self):
        """Test that claims are linked to topic evidence."""
        tracker = EvolutionTracker()
        topics = [
            {"topic": "LangChain", "signal_score": 1.5, "evidence_count": 2, "evidence_docs": ["d1"]},
        ]
        claims = [
            {"claim_id": "c1", "subject": "LangChain", "content": "LangChain released new version", "sentiment": "positive"},
        ]
        insights = tracker.generate_topic_insights(topics, claims)
        assert "c1" in insights[0]["evidence"]


class TestGenerateRecommendedReading:
    """Tests for generate_recommended_reading method."""

    def test_no_docs_generates_from_topics(self):
        """Test that recommendations are generated from topics when no docs."""
        tracker = EvolutionTracker()
        topics = [
            {"topic": "agent", "signal_score": 1.5},
            {"topic": "mcp", "signal_score": 1.0},
        ]
        recs = tracker.generate_recommended_reading(topics, [], top_n=2)
        assert len(recs) == 2
        assert recs[0]["title"] == "agent"
        assert recs[0]["source"] == "Generated insight"

    def test_docs_with_topic_overlap(self):
        """Test that docs matching topics get higher scores."""
        tracker = EvolutionTracker()
        topics = [
            {"topic": "agent", "signal_score": 1.5},
        ]
        docs = [
            {"doc_id": "1", "topic_candidates": ["agent", "tool-use"], "signal_score": 0.8, "title": "Agent Doc"},
            {"doc_id": "2", "topic_candidates": ["other"], "signal_score": 0.8, "title": "Other Doc"},
        ]
        recs = tracker.generate_recommended_reading(topics, docs, top_n=2)
        assert recs[0]["title"] == "Agent Doc"
        assert recs[0]["relevance_score"] > recs[1]["relevance_score"]

    def test_top_n_limit(self):
        """Test that top_n properly limits results."""
        tracker = EvolutionTracker()
        topics = [{"topic": f"topic-{i}", "signal_score": 1.0} for i in range(3)]
        recs = tracker.generate_recommended_reading(topics, [], top_n=2)
        assert len(recs) == 2


class TestGenerateOpenQuestions:
    """Tests for generate_open_questions method."""

    def test_empty_inputs(self):
        """Test with empty inputs."""
        tracker = EvolutionTracker()
        questions = tracker.generate_open_questions([], [])
        assert questions == []

    def test_conflicting_sentiments(self):
        """Test detection of conflicting claims."""
        tracker = EvolutionTracker()
        claims = [
            {"claim_id": "c1", "subject": "Project X", "content": "Project X will succeed", "sentiment": "positive", "novelty": "evolving"},
            {"claim_id": "c2", "subject": "Project X", "content": "Project X has problems", "sentiment": "negative", "novelty": "evolving"},
        ]
        questions = tracker.generate_open_questions(claims, [])
        assert len(questions) >= 1
        assert any("succeed" in q["question"].lower() or "challenges" in q["question"].lower() for q in questions)

    def test_question_patterns(self):
        """Test detection of question patterns in claims."""
        tracker = EvolutionTracker()
        claims = [
            {"claim_id": "c1", "subject": "AI", "predicate": "should evolve", "content": "How should AI evolve?", "sentiment": "neutral", "novelty": "established"},
        ]
        questions = tracker.generate_open_questions(claims, [])
        assert len(questions) >= 1

    def test_novel_claims_generate_questions(self):
        """Test that novelty='new' claims generate questions."""
        tracker = EvolutionTracker()
        claims = [
            {"claim_id": "c1", "subject": "NewTech", "content": "NewTech emerged", "sentiment": "neutral", "novelty": "new"},
        ]
        questions = tracker.generate_open_questions(claims, [])
        assert len(questions) >= 1
        assert any("newTech" in q["question"].lower() or "field" in q["question"].lower() for q in questions)

    def test_deduplication(self):
        """Test that duplicate questions are removed."""
        tracker = EvolutionTracker()
        claims = [
            {"claim_id": "c1", "subject": "X", "content": "Will X succeed?", "sentiment": "neutral", "novelty": "evolving"},
            {"claim_id": "c2", "subject": "X", "content": "Will X succeed?", "sentiment": "neutral", "novelty": "evolving"},
        ]
        questions = tracker.generate_open_questions(claims, [])
        # Should deduplicate to 1
        question_texts = [q["question"].lower() for q in questions]
        assert question_texts.count("will x succeed?") == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
