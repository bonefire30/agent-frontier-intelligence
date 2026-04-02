import sys
sys.path.insert(0, "C:\\Users\\28796\\Desktop\\claudeCodeWorkSpace\\agent-frontier-intelligence")

from analysis.analyzer import TopicAnalyzer


def test_correlate_claims_with_topics():
    analyzer = TopicAnalyzer()
    topics = [{"topic": "agent", "signal_score": 0.9}]
    claims = [
        {"subject": "OpenAI", "predicate": "released", "content": "OpenAI released agent SDK", "topic_candidates": ["agent"]},
    ]
    result = analyzer.correlate_claims_with_topics(topics, claims)
    assert "agent" in result
    assert len(result["agent"]) == 1


def test_aggregate_claims():
    analyzer = TopicAnalyzer()
    claims = [
        {"subject": "OpenAI", "predicate": "released", "content": "OpenAI released agent SDK", "evidence_links": ["doc1"]},
        {"subject": "OpenAI", "predicate": "released", "content": "OpenAI released agent SDK", "evidence_links": ["doc2"]}
    ]
    result = analyzer.aggregate_claims(claims)
    assert len(result) == 1
    assert result[0]["count"] == 2


def test_calculate_topic_scores():
    analyzer = TopicAnalyzer()
    topics = [{"topic": "agent", "signal_score": 0.5}]
    claims = [{"subject": "OpenAI", "content": "OpenAI released agent", "topic_candidates": ["agent"], "novelty": "new", "evidence_links": []}]
    docs = [{"doc_id": "doc1", "signal_score": 0.8}]
    result = analyzer.calculate_topic_scores(topics, claims, docs)
    assert result[0]["topic"] == "agent"
    assert result[0]["signal_score"] > 0.5


def test_detect_trends():
    analyzer = TopicAnalyzer()
    current = [{"topic": "mcp", "signal_score": 0.9}]
    previous = [{"topic": "mcp", "signal_score": 0.5}]
    result = analyzer.detect_trends(current, previous)
    mcp_trend = next(t for t in result if t["topic"] == "mcp")
    assert mcp_trend["direction"] == "trending_up"


if __name__ == "__main__":
    test_correlate_claims_with_topics()
    print("test_correlate_claims_with_topics passed")
    test_aggregate_claims()
    print("test_aggregate_claims passed")
    test_calculate_topic_scores()
    print("test_calculate_topic_scores passed")
    test_detect_trends()
    print("test_detect_trends passed")
    print("All tests passed!")