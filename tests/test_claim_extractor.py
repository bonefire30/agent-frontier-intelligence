"""
Tests for ClaimExtractor Module
"""

import pytest
from unittest.mock import patch, MagicMock
from extraction.claim_extractor import ClaimExtractor


def test_claim_extractor_extract_single():
    """Test extracting claims from a single content."""
    mock_response = '''{
        "claims": [
            {
                "subject": "Anthropic",
                "predicate": "released Claude 4 with improved agent capabilities",
                "content": "Anthropic released Claude 4 with improved agent capabilities",
                "sentiment": "positive",
                "novelty": "new"
            },
            {
                "subject": "OpenAI",
                "predicate": "announced GPT-5 release date",
                "content": "OpenAI announced GPT-5 for Q3 2026",
                "sentiment": "neutral",
                "novelty": "evolving"
            }
        ]
    }'''

    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = mock_response
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor()
        claims = extractor.extract("doc-001", "Anthropic released Claude 4. OpenAI announced GPT-5.")

        assert len(claims) == 2
        assert claims[0]["subject"] == "Anthropic"
        assert claims[0]["predicate"] == "released Claude 4 with improved agent capabilities"
        assert claims[0]["sentiment"] == "positive"
        assert claims[0]["novelty"] == "new"
        assert claims[0]["claim_id"].startswith("claim-")
        assert claims[0]["doc_id"] == "doc-001"
        assert claims[0]["evidence_links"] == []

        assert claims[1]["subject"] == "OpenAI"
        assert claims[1]["sentiment"] == "neutral"
        assert claims[1]["novelty"] == "evolving"


def test_claim_extractor_extract_empty_claims():
    """Test extracting when no claims are found."""
    mock_response = '{"claims": []}'

    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = mock_response
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor()
        claims = extractor.extract("doc-002", "Some content with no clear claims.")

        assert len(claims) == 0


def test_claim_extractor_extract_invalid_json():
    """Test handling of invalid JSON response."""
    mock_response = "This is not JSON"

    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = mock_response
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor()
        claims = extractor.extract("doc-003", "Some content.")

        assert len(claims) == 0


def test_claim_extractor_extract_batch():
    """Test batch extraction of claims using new batch format."""
    # New batch format uses claims_per_doc
    mock_response = '''{
        "claims_per_doc": [
            [
                {
                    "subject": "Google",
                    "predicate": "announced Gemini 2.0",
                    "content": "Google announced Gemini 2.0",
                    "sentiment": "positive",
                    "novelty": "new"
                }
            ],
            [
                {
                    "subject": "Microsoft",
                    "predicate": "released Copilot X",
                    "content": "Microsoft released Copilot X",
                    "sentiment": "positive",
                    "novelty": "new"
                }
            ]
        ]
    }'''

    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = mock_response
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor(batch_size=10)
        doc_id_contents = [
            ("doc-g1", "Google announced Gemini 2.0."),
            ("doc-m1", "Microsoft released Copilot X.")
        ]
        results = extractor.extract_batch(doc_id_contents)

        assert len(results) == 2
        assert len(results[0]) == 1
        assert results[0][0]["subject"] == "Google"
        assert len(results[1]) == 1
        assert results[1][0]["subject"] == "Microsoft"


def test_claim_extractor_extract_batch_multiple_claims():
    """Test batch extraction with multiple claims per content."""
    mock_response = '''{
        "claims_per_doc": [
            [
                {
                    "subject": "AI Labs",
                    "predicate": "released model v1",
                    "content": "First claim",
                    "sentiment": "positive",
                    "novelty": "new"
                },
                {
                    "subject": "AI Labs",
                    "predicate": "announced model v2 plans",
                    "content": "Second claim",
                    "sentiment": "neutral",
                    "novelty": "evolving"
                }
            ]
        ]
    }'''

    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = mock_response
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor(batch_size=10)
        results = extractor.extract_batch([("doc-ai1", "Single content with multiple claims.")])

        assert len(results) == 1
        assert len(results[0]) == 2


def test_claim_extractor_prompt_format():
    """Test that the prompt is formatted correctly."""
    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = '{"claims": []}'
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor()
        test_content = "Test content here"
        extractor.extract("doc-p1", test_content)

        # Verify chat was called with correct structure
        mock_instance.chat.assert_called_once()
        call_args = mock_instance.chat.call_args
        messages = call_args[0][0]

        assert len(messages) == 1
        assert messages[0]["role"] == "user"
        assert test_content in messages[0]["content"]
        assert "JSON" in messages[0]["content"]


def test_claim_extractor_uses_low_temperature():
    """Test that extraction uses low temperature (0.3) for consistency."""
    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = '{"claims": []}'
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor()
        extractor.extract("doc-low1", "Test content")

        # Verify chat was called with temperature=0.3
        call_args = mock_instance.chat.call_args
        temperature = call_args[1].get("temperature", call_args[0][1] if len(call_args[0]) > 1 else None)
        assert temperature == 0.3


def test_claim_extractor_default_llm_client():
    """Test that ClaimExtractor creates default LLM client when none provided."""
    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = '{"claims": []}'
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor()
        # Access the llm attribute to trigger client creation
        _ = extractor.llm
        MockLLMClient.assert_called_once()


def test_claim_extractor_preserves_sentiment_and_novelty():
    """Test that sentiment and novelty are preserved correctly."""
    mock_response = '''{
        "claims": [
            {
                "subject": "Test",
                "predicate": "test predicate",
                "content": "test content",
                "sentiment": "negative",
                "novelty": "established"
            }
        ]
    }'''

    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = mock_response
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor()
        claims = extractor.extract("doc-sent1", "Test content")

        assert len(claims) == 1
        assert claims[0]["sentiment"] == "negative"
        assert claims[0]["novelty"] == "established"


def test_claim_extractor_unique_claim_ids():
    """Test that each claim gets a unique claim_id (different UUIDs)."""
    mock_response = '''{
        "claims": [
            {
                "subject": "Company A",
                "predicate": "released product A",
                "content": "First claim content",
                "sentiment": "positive",
                "novelty": "new"
            },
            {
                "subject": "Company B",
                "predicate": "released product B",
                "content": "Second claim content",
                "sentiment": "neutral",
                "novelty": "evolving"
            },
            {
                "subject": "Company C",
                "predicate": "released product C",
                "content": "Third claim content",
                "sentiment": "negative",
                "novelty": "established"
            }
        ]
    }'''

    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = mock_response
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor()
        claims = extractor.extract("doc-uniq1", "Multiple claims content")

        assert len(claims) == 3
        claim_ids = [c["claim_id"] for c in claims]
        assert len(set(claim_ids)) == 3, "All claim_ids should be unique"
        assert all(cid.startswith("claim-") for cid in claim_ids)


def test_claim_extractor_batch_partial_failure():
    """Test batch extraction with partial failure returns empty lists for failed."""
    # First call succeeds, second fails with JSON error
    mock_success_response = '''{
        "claims_per_doc": [
            [
                {
                    "subject": "Google",
                    "predicate": "announced Gemini",
                    "content": "Google announced Gemini",
                    "sentiment": "positive",
                    "novelty": "new"
                }
            ]
        ]
    }'''

    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        # Return success for first batch call, fail for second
        mock_instance.chat.side_effect = [
            mock_success_response,
            Exception("JSON decode error")
        ]
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor(batch_size=1)
        doc_id_contents = [("doc-g1", "Google announcement"), ("doc-m1", "Microsoft announcement")]
        results = extractor.extract_batch(doc_id_contents)

        # First should have results, second should be empty list due to failure
        assert len(results) == 2
        assert len(results[0]) == 1
        assert results[0][0]["subject"] == "Google"
        assert results[1] == []  # Failed extraction returns empty list


def test_claim_extractor_batch_all_fail():
    """Test batch extraction when all calls fail returns list of empty lists."""
    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.side_effect = Exception("API Error")
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor(batch_size=1)
        doc_id_contents = [("doc-a1", "Content A"), ("doc-b1", "Content B"), ("doc-c1", "Content C")]
        results = extractor.extract_batch(doc_id_contents)

        # All extractions failed, should return empty lists
        assert len(results) == 3
        for result in results:
            assert result == []


def test_claim_extractor_batch_empty_contents():
    """Test batch extraction with empty contents list."""
    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor()
        results = extractor.extract_batch([])

        assert results == []


def test_claim_extractor_batch_uses_batch_size():
    """Test that extractor respects batch_size parameter."""
    mock_response = '{"claims_per_doc": []}'

    with patch("extraction.claim_extractor.LLMClient") as MockLLMClient:
        mock_instance = MagicMock()
        mock_instance.chat.return_value = mock_response
        MockLLMClient.return_value = mock_instance

        extractor = ClaimExtractor(batch_size=5)
        assert extractor.batch_size == 5

        # 10 items with batch_size=5 should make 2 calls
        doc_id_contents = [(f"doc-{i}", f"content {i}") for i in range(10)]
        extractor.extract_batch(doc_id_contents)

        assert mock_instance.chat.call_count == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
