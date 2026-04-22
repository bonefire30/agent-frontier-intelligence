"""
Shared LLM Client with retry and exponential backoff
"""

import json
import os
import time
import requests
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ToolCall:
    """Single tool invocation from the model."""

    id: str
    name: str
    arguments: Dict[str, Any]


@dataclass
class ChatWithToolsResult:
    """Result of chat_with_tools: either assistant text or tool calls."""

    content: Optional[str] = None
    tool_calls: List[ToolCall] = field(default_factory=list)

    @property
    def has_tool_calls(self) -> bool:
        return len(self.tool_calls) > 0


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

    def chat_with_tools(
        self,
        messages: list,
        tools: list,
        temperature: float = 0.3,
        tool_choice: str = "auto",
    ) -> ChatWithToolsResult:
        """
        Chat with optional function/tool calling (OpenAI-compatible).
        DeepSeek uses the same format as OpenAI tools.

        Args:
            messages: Chat messages (may include tool results)
            tools: List of tool definitions, each {"type": "function", "function": {...}}
            temperature: Sampling temperature
            tool_choice: "auto" | "none" | or forced tool object

        Returns:
            ChatWithToolsResult with either content or tool_calls (or both empty on error shape)
        """
        delay = self.initial_delay
        last_exception = None

        if not self.api_key:
            raise ValueError(
                f"LLM API key not set. "
                f"Set {self.provider.upper()}_API_KEY environment variable."
            )

        for attempt in range(self.max_retries + 1):
            try:
                if self.provider == "deepseek":
                    return self._call_deepseek_with_tools(
                        messages, tools, temperature, tool_choice
                    )
                return self._call_openai_with_tools(
                    messages, tools, temperature, tool_choice
                )
            except Exception as e:
                last_exception = e
                if not self._is_retryable(e):
                    raise
                if attempt < self.max_retries:
                    time.sleep(delay)
                    delay *= self.backoff_factor
                else:
                    break

        raise last_exception

    def _call_deepseek_with_tools(
        self,
        messages: list,
        tools: list,
        temperature: float,
        tool_choice: str,
    ) -> ChatWithToolsResult:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        data: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            data["tools"] = tools
            data["tool_choice"] = tool_choice

        response = requests.post(url, headers=headers, json=data, timeout=(30, 120))

        if response.status_code != 200:
            raise Exception(f"API错误: {response.status_code} - {response.text}")

        json_data = response.json()
        if "choices" not in json_data or not json_data["choices"]:
            raise ValueError("响应缺少choices字段")
        choice = json_data["choices"][0]
        msg = choice.get("message") or {}
        finish_reason = choice.get("finish_reason") or ""

        tool_calls_raw = msg.get("tool_calls") or []
        parsed_calls: List[ToolCall] = []
        for tc in tool_calls_raw:
            fn = tc.get("function") or {}
            name = fn.get("name") or ""
            args_str = fn.get("arguments") or "{}"
            try:
                args = json.loads(args_str) if isinstance(args_str, str) else args_str
            except json.JSONDecodeError:
                args = {}
            parsed_calls.append(
                ToolCall(id=tc.get("id") or "", name=name, arguments=args if isinstance(args, dict) else {})
            )

        content = msg.get("content")
        if content is None:
            content = ""
        # Some models return empty string when only tool_calls
        return ChatWithToolsResult(
            content=content if content else None,
            tool_calls=parsed_calls,
        )

    def _call_openai_with_tools(
        self,
        messages: list,
        tools: list,
        temperature: float,
        tool_choice: str,
    ) -> ChatWithToolsResult:
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = tool_choice

        response = client.chat.completions.create(**kwargs)
        msg = response.choices[0].message
        parsed_calls: List[ToolCall] = []
        if getattr(msg, "tool_calls", None):
            for tc in msg.tool_calls:
                fn = tc.function
                try:
                    args = json.loads(fn.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                parsed_calls.append(
                    ToolCall(id=tc.id, name=fn.name, arguments=args)
                )
        content = msg.content
        return ChatWithToolsResult(
            content=content,
            tool_calls=parsed_calls,
        )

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
