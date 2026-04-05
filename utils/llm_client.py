"""
Shared LLM Client with retry and exponential backoff
"""

import os
import time
import requests
from typing import List


class LLMClient:
    """LLM Client with automatic retry and exponential backoff"""

    DEFAULT_MAX_RETRIES = 3
    DEFAULT_BACKOFF_FACTOR = 2.0
    DEFAULT_INITIAL_DELAY = 1.0

    def __init__(
        self,
        provider: str = "deepseek",
        model: str = None,
        api_key: str = None,
        base_url: str = None,
        max_retries: int = None,
        backoff_factor: float = None,
        initial_delay: float = None,
    ):
        self.provider = provider.lower()

        # Configuration
        if self.provider == "deepseek":
            self.model = model or "deepseek-chat"
            self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY", "")
            self.base_url = base_url or "https://api.deepseek.com"
        else:
            self.model = model or "gpt-4o-mini"
            self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
            self.base_url = base_url or "https://api.openai.com/v1"

        if not self.api_key:
            raise ValueError(
                f"LLM API key not set. "
                f"Set {self.provider.upper()}_API_KEY environment variable. "
                f"Get your key at: https://{self.provider}.com/api"
            )

        # Retry configuration
        self.max_retries = max_retries if max_retries is not None else self.DEFAULT_MAX_RETRIES
        self.backoff_factor = backoff_factor if backoff_factor is not None else self.DEFAULT_BACKOFF_FACTOR
        self.initial_delay = initial_delay if initial_delay is not None else self.DEFAULT_INITIAL_DELAY

    def chat(self, messages: list, temperature: float = 0.7) -> str:
        """
        Call LLM with automatic retry and exponential backoff.

        Args:
            messages: [{"role": "user", "content": "..."}]
            temperature: Temperature parameter

        Returns:
            LLM response content

        Raises:
            Exception: If all retries are exhausted
        """
        delay = self.initial_delay
        last_exception = None

        # Fast-fail: check API key before any network call
        if not self.api_key:
            raise ValueError(
                f"LLM API key not set. "
                f"Set {self.provider.upper()}_API_KEY environment variable. "
                f"Get your key at: https://{self.provider}.com/api"
            )

        for attempt in range(self.max_retries + 1):
            try:
                if self.provider == "deepseek":
                    return self._call_deepseek(messages, temperature)
                else:
                    return self._call_openai(messages, temperature)
            except Exception as e:
                last_exception = e

                # Check if retryable error
                if not self._is_retryable(e):
                    raise

                if attempt < self.max_retries:
                    time.sleep(delay)
                    delay *= self.backoff_factor
                else:
                    break

        raise last_exception

    def _is_retryable(self, error: Exception) -> bool:
        """
        Determine if an error is retryable.

        Args:
            error: The exception that occurred

        Returns:
            True if retryable, False otherwise
        """
        error_str = str(error).lower()
        retryable_statuses = ["429", "500", "502", "503", "504"]

        # Check for rate limit or server errors
        for status in retryable_statuses:
            if status in error_str:
                return True

        # Check for timeout
        if "timeout" in error_str:
            return True

        return False

    def _call_deepseek(self, messages: list, temperature: float) -> str:
        """Call DeepSeek API"""
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        data = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature
        }

        response = requests.post(url, headers=headers, json=data, timeout=(30, 120))

        if response.status_code == 200:
            json_data = response.json()
            if "choices" not in json_data or not json_data["choices"]:
                raise ValueError("响应缺少choices字段")
            choice = json_data["choices"][0]
            if "message" not in choice or "content" not in choice["message"]:
                raise ValueError("响应缺少message.content字段")
            return choice["message"]["content"]
        else:
            raise Exception(f"API错误: {response.status_code} - {response.text}")

    def _call_openai(self, messages: list, temperature: float) -> str:
        """Call OpenAI API"""
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature
        )

        return response.choices[0].message.content
