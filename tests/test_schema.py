"""
Tests for AFI Schema Definitions
"""

import pytest
from datetime import datetime
from typing import List

from schema import (
    Claim,
    IntelligenceDocument,
    Entity,
    SOURCE_TYPES,
    SENTIMENT_VALUES,
    NOVELTY_VALUES,
    ENTITY_TYPES,
)


class TestClaim:
    """Tests for Claim TypedDict"""

    def test_claim_creation_with_all_fields(self):
        """Test creating a Claim with all required fields"""
        claim: Claim = {
            "claim_id": "claim-001",
            "content": "LangChain released a new feature for agentic workflows",
            "subject": "LangChain",
            "predicate": "released a new feature for",
            "evidence_links": ["https://twitter.com/langchain/status/123"],
            "sentiment": "positive",
            "novelty": "new",
        }

        assert claim["claim_id"] == "claim-001"
        assert claim["sentiment"] == "positive"
        assert claim["novelty"] == "new"
        assert len(claim["evidence_links"]) == 1

    def test_claim_sentiment_validation(self):
        """Test that sentiment accepts valid values"""
        for sentiment in SENTIMENT_VALUES:
            claim: Claim = {
                "claim_id": "test",
                "content": "test",
                "subject": "test",
                "predicate": "test",
                "evidence_links": [],
                "sentiment": sentiment,
                "novelty": "new",
            }
            assert claim["sentiment"] == sentiment

    def test_claim_novelty_validation(self):
        """Test that novelty accepts valid values"""
        for novelty in NOVELTY_VALUES:
            claim: Claim = {
                "claim_id": "test",
                "content": "test",
                "subject": "test",
                "predicate": "test",
                "evidence_links": [],
                "sentiment": "neutral",
                "novelty": novelty,
            }
            assert claim["novelty"] == novelty


class TestIntelligenceDocument:
    """Tests for IntelligenceDocument TypedDict"""

    def test_intelligence_document_creation(self):
        """Test creating an IntelligenceDocument with all required fields"""
        now = datetime.now()
        claim: Claim = {
            "claim_id": "claim-001",
            "content": "OpenAI released GPT-5",
            "subject": "OpenAI",
            "predicate": "released",
            "evidence_links": ["https://github.com/openai/gpt5"],
            "sentiment": "positive",
            "novelty": "new",
        }

        doc: IntelligenceDocument = {
            "doc_id": "doc-001",
            "source_id": "tweet-123",
            "source_type": "twitter",
            "source_url": "https://twitter.com/user/status/123",
            "published_at": now,
            "collected_at": now,
            "raw_content": "OpenAI just released GPT-5!",
            "entity_candidates": ["OpenAI"],
            "topic_candidates": ["AI", "GPT-5"],
            "extracted_claims": [claim],
            "signal_score": 0.85,
            "is_verified": False,
        }

        assert doc["doc_id"] == "doc-001"
        assert doc["source_type"] == "twitter"
        assert len(doc["extracted_claims"]) == 1
        assert doc["extracted_claims"][0]["subject"] == "OpenAI"

    def test_forward_reference_claim_in_document(self):
        """Test that forward reference to Claim works in IntelligenceDocument"""
        claim: Claim = {
            "claim_id": "claim-002",
            "content": "Anthropic released Claude 4",
            "subject": "Anthropic",
            "predicate": "released",
            "evidence_links": [],
            "sentiment": "positive",
            "novelty": "new",
        }

        doc: IntelligenceDocument = {
            "doc_id": "doc-002",
            "source_id": "gh-issue-456",
            "source_type": "github",
            "source_url": "https://github.com/anthropic/claude/issues/456",
            "published_at": datetime.now(),
            "collected_at": datetime.now(),
            "raw_content": "Claude 4 is now available",
            "entity_candidates": ["Anthropic"],
            "topic_candidates": ["Claude"],
            "extracted_claims": [claim],
            "signal_score": 0.9,
            "is_verified": True,
        }

        # Verify the claim is properly nested
        assert isinstance(doc["extracted_claims"], list)
        assert doc["extracted_claims"][0]["claim_id"] == "claim-002"

    def test_source_type_validation(self):
        """Test that source_type accepts valid values"""
        for source_type in SOURCE_TYPES:
            doc: IntelligenceDocument = {
                "doc_id": "doc-test",
                "source_id": "test",
                "source_type": source_type,
                "source_url": "https://example.com",
                "published_at": datetime.now(),
                "collected_at": datetime.now(),
                "raw_content": "test content",
                "entity_candidates": [],
                "topic_candidates": [],
                "extracted_claims": [],
                "signal_score": 0.0,
                "is_verified": False,
            }
            assert doc["source_type"] == source_type


class TestEntity:
    """Tests for Entity TypedDict"""

    def test_entity_creation_with_all_fields(self):
        """Test creating an Entity with all required fields"""
        now = datetime.now()

        entity: Entity = {
            "entity_id": "entity-001",
            "name": "LangChain",
            "aliases": ["LangChain", "langchain"],
            "entity_type": "framework",
            "domain": "AI/LLM",
            "github_handle": "langchain-ai/langchain",
            "twitter_handle": "langchain",
            "first_seen": now,
            "last_seen": now,
        }

        assert entity["name"] == "LangChain"
        assert entity["entity_type"] == "framework"
        assert entity["github_handle"] == "langchain-ai/langchain"

    def test_entity_with_optional_fields(self):
        """Test creating an Entity with optional fields set to None"""
        now = datetime.now()

        entity: Entity = {
            "entity_id": "entity-002",
            "name": "John Doe",
            "aliases": ["John"],
            "entity_type": "person",
            "domain": "AI Research",
            "github_handle": None,
            "twitter_handle": None,
            "first_seen": now,
            "last_seen": now,
        }

        assert entity["github_handle"] is None
        assert entity["twitter_handle"] is None

    def test_entity_type_validation(self):
        """Test that entity_type accepts valid values"""
        now = datetime.now()

        for entity_type in ENTITY_TYPES:
            entity: Entity = {
                "entity_id": "test",
                "name": "Test",
                "aliases": [],
                "entity_type": entity_type,
                "domain": "test",
                "github_handle": None,
                "twitter_handle": None,
                "first_seen": now,
                "last_seen": now,
            }
            assert entity["entity_type"] == entity_type

    def test_entity_aliases(self):
        """Test entity with multiple aliases"""
        now = datetime.now()

        entity: Entity = {
            "entity_id": "entity-003",
            "name": "OpenAI",
            "aliases": ["OpenAI", "Open AI", "openai"],
            "entity_type": "company",
            "domain": "AI",
            "github_handle": "openai",
            "twitter_handle": "OpenAI",
            "first_seen": now,
            "last_seen": now,
        }

        assert len(entity["aliases"]) == 3
        assert "openai" in entity["aliases"]


class TestConstants:
    """Tests for schema constants"""

    def test_source_types(self):
        """Test SOURCE_TYPES contains expected values"""
        assert "twitter" in SOURCE_TYPES
        assert "github" in SOURCE_TYPES
        assert len(SOURCE_TYPES) == 2

    def test_sentiment_values(self):
        """Test SENTIMENT_VALUES contains expected values"""
        assert "positive" in SENTIMENT_VALUES
        assert "neutral" in SENTIMENT_VALUES
        assert "negative" in SENTIMENT_VALUES
        assert len(SENTIMENT_VALUES) == 3

    def test_novelty_values(self):
        """Test NOVELTY_VALUES contains expected values"""
        assert "new" in NOVELTY_VALUES
        assert "evolving" in NOVELTY_VALUES
        assert "established" in NOVELTY_VALUES
        assert len(NOVELTY_VALUES) == 3

    def test_entity_types(self):
        """Test ENTITY_TYPES contains expected values"""
        assert "person" in ENTITY_TYPES
        assert "team" in ENTITY_TYPES
        assert "company" in ENTITY_TYPES
        assert "framework" in ENTITY_TYPES
        assert "protocol" in ENTITY_TYPES
        assert len(ENTITY_TYPES) == 5
