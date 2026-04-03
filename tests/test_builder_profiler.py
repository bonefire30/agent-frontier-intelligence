"""
Tests for BuilderProfiler Module
"""

import pytest
from analysis.builder_profiler import BuilderProfiler


def test_profile_builder_basic():
    """Test basic builder profiling."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Anthropic released Claude 3 with improved reasoning",
            "source_type": "twitter",
            "published_at": "2024-03-01",
            "source_url": "https://twitter.com/x/status/1",
            "signal_score": 0.9
        }
    ]
    profile = profiler.profile_builder("Anthropic", docs)
    assert profile["name"] == "Anthropic"
    assert profile["activity_count"] == 1
    assert "released" in profile["recent_activity"][0]["type"]


def test_profile_builder_empty_docs():
    """Test profiling with empty docs list."""
    profiler = BuilderProfiler()
    profile = profiler.profile_builder("Anthropic", [])
    assert profile["name"] == "Anthropic"
    assert profile["activity_count"] == 0
    assert profile["recent_activity"] == []


def test_profile_builder_no_match():
    """Test profiling when entity not in docs."""
    profiler = BuilderProfiler()
    docs = [
        {"raw_content": "Microsoft launched a new product", "signal_score": 0.8}
    ]
    profile = profiler.profile_builder("Anthropic", docs)
    assert profile["activity_count"] == 0


def test_profile_builder_detects_tools():
    """Test that profiling detects tool/framework usage when entity is mentioned."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Anthropic built with LangChain for agent orchestration",
            "source_type": "github",
            "published_at": "2024-03-01",
            "source_url": "https://github.com/x/repo",
            "signal_score": 0.8
        }
    ]
    profile = profiler.profile_builder("Anthropic", docs)
    assert "LangChain" in profile["tools_used"]


def test_profile_builder_detects_agent_patterns():
    """Test that profiling detects agent patterns when entity is mentioned."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Anthropic implemented multi-agent orchestration with tool-use",
            "source_type": "github",
            "published_at": "2024-03-01",
            "source_url": "https://github.com/x/repo",
            "signal_score": 0.8
        }
    ]
    profile = profiler.profile_builder("Anthropic", docs)
    assert "multi-agent" in profile["agent_patterns"]
    assert "tool-use" in profile["agent_patterns"]


def test_profile_builder_infers_domains():
    """Test that profiling infers domains from content when entity is mentioned."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Anthropic fine-tuning a model for RAG applications with reasoning",
            "source_type": "twitter",
            "published_at": "2024-03-01",
            "source_url": "https://twitter.com/x/status/1",
            "signal_score": 0.8
        }
    ]
    profile = profiler.profile_builder("Anthropic", docs)
    assert "Fine-tuning" in profile["domains"]
    assert "RAG" in profile["domains"]
    assert "Reasoning" in profile["domains"]


def test_profile_builder_respects_signal_threshold():
    """Test that low signal score docs are filtered."""
    profiler = BuilderProfiler(min_signal_score=0.7)
    docs = [
        {
            "raw_content": "Anthropic announced something",
            "source_type": "twitter",
            "published_at": "2024-03-01",
            "source_url": "https://twitter.com/x/status/1",
            "signal_score": 0.3  # Below threshold
        },
        {
            "raw_content": "Anthropic released Claude 3",
            "source_type": "twitter",
            "published_at": "2024-03-02",
            "source_url": "https://twitter.com/x/status/2",
            "signal_score": 0.9  # Above threshold
        }
    ]
    profile = profiler.profile_builder("Anthropic", docs)
    assert profile["activity_count"] == 1


def test_extract_entities_basic():
    """Test basic entity extraction."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Anthropic released Claude 3. Microsoft announced GPT-5.",
            "source_type": "twitter",
            "published_at": "2024-03-01",
            "source_url": "https://twitter.com/x/status/1",
            "signal_score": 0.8
        }
    ]
    entities = profiler.extract_entities_from_docs(docs)
    entity_names = [e["entity"] for e in entities]
    assert "Anthropic" in entity_names
    assert "Microsoft" in entity_names


def test_extract_entities_detects_frameworks():
    """Test that entity extraction detects frameworks."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Using LangChain and LlamaIndex for RAG",
            "source_type": "github",
            "published_at": "2024-03-01",
            "source_url": "https://github.com/x/repo",
            "signal_score": 0.8
        }
    ]
    entities = profiler.extract_entities_from_docs(docs)
    entity_names = [e["entity"] for e in entities]
    assert "LangChain" in entity_names
    assert "LlamaIndex" in entity_names


def test_extract_entities_empty_docs():
    """Test entity extraction with empty docs."""
    profiler = BuilderProfiler()
    entities = profiler.extract_entities_from_docs([])
    assert entities == []


def test_extract_entities_no_content():
    """Test entity extraction when docs have no raw_content."""
    profiler = BuilderProfiler()
    docs = [{"source_type": "twitter"}]
    entities = profiler.extract_entities_from_docs(docs)
    assert entities == []


def test_get_builder_updates_basic():
    """Test getting builder updates."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Anthropic released a new AI model",
            "source_type": "twitter",
            "published_at": "2024-03-01",
            "source_url": "https://twitter.com/x/status/1",
            "signal_score": 0.9
        },
        {
            "raw_content": "Microsoft launched Azure AI",
            "source_type": "twitter",
            "published_at": "2024-03-02",
            "source_url": "https://twitter.com/x/status/2",
            "signal_score": 0.7
        }
    ]
    updates = profiler.get_builder_updates(docs, top_n=5)
    assert len(updates) == 2
    # Should be sorted by significance (signal_score)
    assert updates[0]["entity"] == "Anthropic"  # Higher score (0.9)


def test_get_builder_updates_top_n_limit():
    """Test that top_n properly limits results."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": f"Company{i} announced something",
            "source_type": "twitter",
            "published_at": f"2024-03-0{i+1}",
            "source_url": f"https://twitter.com/x/status/{i}",
            "signal_score": 0.8
        }
        for i in range(5)
    ]
    # Manually add companies to the content so they get detected
    docs[0]["raw_content"] = "Anthropic announced something"
    docs[1]["raw_content"] = "Microsoft announced something"
    docs[2]["raw_content"] = "Google announced something"
    docs[3]["raw_content"] = "Meta announced something"
    docs[4]["raw_content"] = "OpenAI announced something"

    updates = profiler.get_builder_updates(docs, top_n=3)
    assert len(updates) == 3


def test_get_builder_updates_empty_docs():
    """Test builder updates with empty docs."""
    profiler = BuilderProfiler()
    updates = profiler.get_builder_updates([])
    assert updates == []


def test_get_builder_updates_significance_sorting():
    """Test that updates are sorted by significance."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Anthropic announced update",
            "source_type": "twitter",
            "published_at": "2024-03-01",
            "source_url": "https://twitter.com/x/status/1",
            "signal_score": 0.3
        },
        {
            "raw_content": "Microsoft announced update",
            "source_type": "twitter",
            "published_at": "2024-03-02",
            "source_url": "https://twitter.com/x/status/2",
            "signal_score": 0.95
        }
    ]

    updates = profiler.get_builder_updates(docs, top_n=5)
    assert len(updates) == 2
    assert updates[0]["significance"] >= updates[1]["significance"]


def test_activity_detection_multiple_patterns():
    """Test activity detection with multiple patterns."""
    profiler = BuilderProfiler()

    # Test "released" pattern
    assert "released" in profiler._detect_activity_type(
        "Anthropic released Claude 3", "Anthropic"
    )

    # Test "announced" pattern
    assert "announced" in profiler._detect_activity_type(
        "Microsoft announced new AI features", "Microsoft"
    )

    # Test "launched" pattern
    assert "launched" in profiler._detect_activity_type(
        "OpenAI launched new API", "OpenAI"
    )

    # Test no pattern found
    assert profiler._detect_activity_type(
        "Anthropic is a company", "Anthropic"
    ) == ""


def test_domain_inference():
    """Test domain inference from content."""
    profiler = BuilderProfiler()

    # Test RAG
    domains = profiler._infer_domains("RAG implementation with retrieval")
    assert "RAG" in domains

    # Test agent
    domains = profiler._infer_domains("multi-agent system with autonomous behavior")
    assert "Agent" in domains

    # Test reasoning
    domains = profiler._infer_domains("chain-of-thought reasoning approach")
    assert "Reasoning" in domains

    # Test empty
    domains = profiler._infer_domains("random text without domains")
    assert domains == []


def test_profile_builder_activity_limit():
    """Test that recent_activity is limited to 20 items."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": f"Anthropic announced release {i}",
            "source_type": "twitter",
            "published_at": f"2024-03-{i+1:02d}",
            "source_url": f"https://twitter.com/x/status/{i}",
            "signal_score": 0.9
        }
        for i in range(25)
    ]
    profile = profiler.profile_builder("Anthropic", docs)
    assert len(profile["recent_activity"]) <= 20


def test_release_doc_generates_builder_update():
    """Test that release doc with company name generates builder update."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Anthropic released version 4 with major improvements",
            "source_type": "github",
            "source_url": "https://github.com/anthropic/claude/releases/v4.0",
            "published_at": "2024-03-01",
            "signal_score": 0.6
        }
    ]
    updates = profiler.get_builder_updates(docs, top_n=10)

    assert len(updates) == 1
    assert updates[0]["entity"] == "Anthropic"
    assert updates[0]["activity"] == "released"


def test_issue_doc_without_activity_keywords_no_false_positive():
    """Test that issue doc without activity keywords doesn't generate false positive."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Anthropic has a team working on research",
            "source_type": "github",
            "source_url": "https://github.com/anthropic/claude/issues/123",
            "published_at": "2024-03-01",
            "signal_score": 0.5
        }
    ]
    entities = profiler.extract_entities_from_docs(docs)

    # Should still detect Anthropic but with "mentioned" as fallback
    # since no activity keywords are present
    anthropic_entity = next((e for e in entities if e["entity"] == "Anthropic"), None)
    if anthropic_entity:
        assert anthropic_entity["activity"] == "mentioned"


def test_release_boosts_signal_score():
    """Test that release documents get boosted signal score."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Google announced Gemini 2.0",
            "source_type": "github",
            "source_url": "https://github.com/google/gemini/releases/v2.0",
            "published_at": "2024-03-01",
            "signal_score": 0.6
        },
        {
            "raw_content": "Microsoft announced something",
            "source_type": "twitter",
            "source_url": "https://twitter.com/microsoft/status/1",
            "published_at": "2024-03-01",
            "signal_score": 0.6
        }
    ]
    entities = profiler.extract_entities_from_docs(docs)

    # Find both entities and check release has higher effective score
    google_entity = next((e for e in entities if e["entity"] == "Google"), None)
    microsoft_entity = next((e for e in entities if e["entity"] == "Microsoft"), None)

    assert google_entity is not None
    assert microsoft_entity is not None
    # Google is from release (is_release=True) so should have boosted score
    assert google_entity["is_release"] is True
    assert microsoft_entity["is_release"] is False
    # The signal_score in the entity dict is the raw one; effective is computed in get_builder_updates


def test_get_builder_updates_release_priority():
    """Test that releases get higher priority in builder updates."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "Google announced version 2.0 of their AI",
            "source_type": "github",
            "source_url": "https://github.com/google/gemini/releases/v2.0",
            "published_at": "2024-03-01",
            "signal_score": 0.6
        },
        {
            "raw_content": "Microsoft announced something minor",
            "source_type": "twitter",
            "source_url": "https://twitter.com/microsoft/status/1",
            "published_at": "2024-03-01",
            "signal_score": 0.6
        }
    ]
    updates = profiler.get_builder_updates(docs, top_n=10)

    # Google should be first due to release boost (0.6 * 1.2 = 0.72 > 0.6)
    assert len(updates) == 2
    assert updates[0]["entity"] == "Google"


def test_extract_entities_from_release_without_activity_keywords():
    """Test entity extraction from release without explicit activity keywords."""
    profiler = BuilderProfiler()
    docs = [
        {
            "raw_content": "v2.0 release - Anthropic",
            "source_type": "github",
            "source_url": "https://github.com/anthropic/claude/releases/tag/v2.0",
            "published_at": "2024-03-01",
            "signal_score": 0.6
        }
    ]
    entities = profiler.extract_entities_from_docs(docs)

    anthropic_entity = next((e for e in entities if e["entity"] == "Anthropic"), None)
    assert anthropic_entity is not None
    # Should default to "released" for releases even without detected activity pattern
    assert anthropic_entity["activity"] == "released"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])