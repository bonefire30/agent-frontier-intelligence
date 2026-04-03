"""
Tests for LLMClient with retry and exponential backoff
"""

import pytest
import time
from unittest.mock import patch, Mock
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from utils.llm_client import LLMClient


class TestLLMClientRetry:
    """Tests for LLM retry and backoff behavior"""

    @patch('utils.llm_client.requests.post')
    def test_429_retry_3x_with_backoff(self, mock_post):
        """Test that 429 errors trigger 3 retries with exponential backoff."""
        # Create mock response for rate limit
        mock_response = Mock()
        mock_response.status_code = 429
        mock_response.text = "Rate limit exceeded"
        mock_response.json.return_value = {}

        # Return 429 three times, then success
        mock_post.side_effect = [
            mock_response,
            mock_response,
            mock_response,
            Mock(status_code=200, json=lambda: {
                "choices": [{"message": {"content": "success"}}]
            })
        ]

        client = LLMClient(provider="deepseek")
        client.api_key = "test-key"

        start_time = time.time()
        result = client.chat([{"role": "user", "content": "test"}])
        elapsed = time.time() - start_time

        assert result == "success"
        assert mock_post.call_count == 4
        # Verify backoff occurred (should be at least 1 + 2 + 4 = 7 seconds)
        assert elapsed >= 7.0

    @patch('utils.llm_client.requests.post')
    def test_500_retry_eventually_succeeds(self, mock_post):
        """Test that 500 errors retry and eventually succeed."""
        # Return 500 twice, then success
        mock_post.side_effect = [
            Mock(status_code=500, text="Server error", json=lambda: {}),
            Mock(status_code=500, text="Server error", json=lambda: {}),
            Mock(status_code=200, json=lambda: {
                "choices": [{"message": {"content": "finally success"}}]
            })
        ]

        client = LLMClient(provider="deepseek")
        client.api_key = "test-key"

        result = client.chat([{"role": "user", "content": "test"}])

        assert result == "finally success"
        assert mock_post.call_count == 3

    @patch('utils.llm_client.requests.post')
    def test_429_exhausted_retries_raises(self, mock_post):
        """Test that exhausted retries on 429 raises the final exception."""
        mock_response = Mock()
        mock_response.status_code = 429
        mock_response.text = "Rate limit exceeded"
        mock_response.json.return_value = {}

        # Always return 429
        mock_post.return_value = mock_response

        client = LLMClient(provider="deepseek", max_retries=3)
        client.api_key = "test-key"

        with pytest.raises(Exception) as exc_info:
            client.chat([{"role": "user", "content": "test"}])

        assert "429" in str(exc_info.value)
        assert mock_post.call_count == 4  # Initial + 3 retries

    @patch('utils.llm_client.requests.post')
    def test_timeout_is_retryable(self, mock_post):
        """Test that timeout errors trigger retry."""
        # First call times out, second succeeds
        mock_post.side_effect = [
            Exception("Request timeout"),
            Mock(status_code=200, json=lambda: {
                "choices": [{"message": {"content": "success after timeout"}}]
            })
        ]

        client = LLMClient(provider="deepseek")
        client.api_key = "test-key"

        result = client.chat([{"role": "user", "content": "test"}])

        assert result == "success after timeout"
        assert mock_post.call_count == 2

    @patch('utils.llm_client.requests.post')
    def test_non_retryable_error_raises_immediately(self, mock_post):
        """Test that non-retryable errors raise immediately without retry."""
        mock_post.side_effect = Exception("Invalid API key")

        client = LLMClient(provider="deepseek")
        client.api_key = "bad-key"

        with pytest.raises(Exception) as exc_info:
            client.chat([{"role": "user", "content": "test"}])

        assert "Invalid API key" in str(exc_info.value)
        assert mock_post.call_count == 1

    @patch('utils.llm_client.requests.post')
    @patch('utils.llm_client.time.sleep')
    def test_custom_retry_configuration(self, mock_sleep, mock_post):
        """Test custom max_retries and backoff_factor."""
        mock_response = Mock()
        mock_response.status_code = 429
        mock_response.text = "Rate limit"
        mock_response.json.return_value = {}

        mock_post.return_value = mock_response

        client = LLMClient(provider="deepseek", max_retries=2, backoff_factor=3.0)
        client.api_key = "test-key"

        with pytest.raises(Exception):
            client.chat([{"role": "user", "content": "test"}])

        assert mock_post.call_count == 3  # Initial + 2 retries
        # Verify sleep was called with correct backoff delays
        # With max_retries=2: attempt 0 fails -> sleep 1.0, attempt 1 fails -> sleep 3.0
        # attempt 2 is last retry, doesn't sleep
        assert mock_sleep.call_count == 2
        # First delay: initial_delay = 1.0
        # Second delay: initial_delay * backoff_factor = 1.0 * 3.0 = 3.0
        assert mock_sleep.call_args_list[0][0][0] == 1.0
        assert mock_sleep.call_args_list[1][0][0] == 3.0


class TestLLMClientIsRetryable:
    """Tests for _is_retryable method"""

    def test_429_is_retryable(self):
        """Test that 429 status code is retryable."""
        client = LLMClient(provider="deepseek")
        error = Exception("API error: 429 - Rate limit exceeded")
        assert client._is_retryable(error) is True

    def test_500_is_retryable(self):
        """Test that 500 status code is retryable."""
        client = LLMClient(provider="deepseek")
        error = Exception("API error: 500 - Internal server error")
        assert client._is_retryable(error) is True

    def test_502_is_retryable(self):
        """Test that 502 status code is retryable."""
        client = LLMClient(provider="deepseek")
        error = Exception("API error: 502 - Bad gateway")
        assert client._is_retryable(error) is True

    def test_503_is_retryable(self):
        """Test that 503 status code is retryable."""
        client = LLMClient(provider="deepseek")
        error = Exception("API error: 503 - Service unavailable")
        assert client._is_retryable(error) is True

    def test_504_is_retryable(self):
        """Test that 504 status code is retryable."""
        client = LLMClient(provider="deepseek")
        error = Exception("API error: 504 - Gateway timeout")
        assert client._is_retryable(error) is True

    def test_timeout_is_retryable(self):
        """Test that timeout errors are retryable."""
        client = LLMClient(provider="deepseek")
        error = Exception("Request timeout")
        assert client._is_retryable(error) is True

    def test_400_not_retryable(self):
        """Test that 400 status code is not retryable."""
        client = LLMClient(provider="deepseek")
        error = Exception("API error: 400 - Bad request")
        assert client._is_retryable(error) is False

    def test_401_not_retryable(self):
        """Test that 401 status code is not retryable."""
        client = LLMClient(provider="deepseek")
        error = Exception("API error: 401 - Unauthorized")
        assert client._is_retryable(error) is False

    def test_generic_error_not_retryable(self):
        """Test that generic errors are not retryable."""
        client = LLMClient(provider="deepseek")
        error = Exception("Something went wrong")
        assert client._is_retryable(error) is False


class TestLLMClientInitialization:
    """Tests for LLMClient initialization"""

    def test_default_deepseek_configuration(self):
        """Test default DeepSeek configuration."""
        client = LLMClient(provider="deepseek")
        assert client.provider == "deepseek"
        assert client.model == "deepseek-chat"
        assert client.base_url == "https://api.deepseek.com"

    def test_default_openai_configuration(self):
        """Test default OpenAI configuration."""
        client = LLMClient(provider="openai")
        assert client.provider == "openai"
        assert client.model == "gpt-4o-mini"
        assert client.base_url == "https://api.openai.com/v1"

    def test_custom_model(self):
        """Test custom model override."""
        client = LLMClient(provider="deepseek", model="custom-model")
        assert client.model == "custom-model"

    def test_custom_api_key(self):
        """Test custom API key."""
        client = LLMClient(provider="deepseek", api_key="my-secret-key")
        assert client.api_key == "my-secret-key"

    def test_default_retry_configuration(self):
        """Test default retry configuration."""
        client = LLMClient(provider="deepseek")
        assert client.max_retries == 3
        assert client.backoff_factor == 2.0
        assert client.initial_delay == 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
