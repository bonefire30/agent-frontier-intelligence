"""Tests for Research Agent tools and ReAct loop (mocked LLM)."""

import json
import unittest
from unittest.mock import MagicMock, patch

from agent.tools import execute_tool, TOOL_DEFINITIONS
from agent.research_agent import ResearchAgent
from utils.llm_client import ChatWithToolsResult, LLMClient, ToolCall


class TestToolDefinitions(unittest.TestCase):
    def test_tool_definitions_have_five_tools(self):
        names = [t["function"]["name"] for t in TOOL_DEFINITIONS]
        self.assertEqual(len(names), 5)
        self.assertIn("search_claims", names)
        self.assertIn("search_documents", names)
        self.assertIn("get_document_detail", names)
        self.assertIn("get_topic_trends", names)
        self.assertIn("get_weekly_report", names)


class TestExecuteTool(unittest.TestCase):
    def test_unknown_tool(self):
        out = execute_tool("nonexistent", {})
        self.assertIn("未知工具", out)

    @patch("agent.tools.ClaimStore.search_advanced")
    def test_search_claims_formats(self, mock_search):
        mock_search.return_value = [
            {
                "claim_id": "c1",
                "doc_id": "d1",
                "subject": "Anthropic",
                "predicate": "released",
                "content": "MCP update",
                "sentiment": "neutral",
                "novelty": "new",
                "created_at": None,
                "source_url": "https://x.com/1",
                "doc_signal": 0.7,
            }
        ]
        out = execute_tool("search_claims", {"query": "MCP", "days": 7})
        self.assertIn("Anthropic", out)
        self.assertIn("MCP", out)
        mock_search.assert_called_once()


class TestResearchAgentLoop(unittest.TestCase):
    def test_returns_text_when_no_tool_calls(self):
        llm = MagicMock(spec=LLMClient)
        llm.chat_with_tools.return_value = ChatWithToolsResult(
            content="最终回答：测试",
            tool_calls=[],
        )
        agent = ResearchAgent(llm_client=llm, max_iterations=3)
        out = agent.run("你好", verbose=False)
        self.assertEqual(out, "最终回答：测试")
        llm.chat_with_tools.assert_called()

    def test_runs_tool_then_finishes(self):
        llm = MagicMock(spec=LLMClient)

        def side_effect(messages, tools, temperature=0.3, tool_choice="auto"):
            if llm.chat_with_tools.call_count == 1:
                return ChatWithToolsResult(
                    content=None,
                    tool_calls=[
                        ToolCall(
                            id="call_1",
                            name="search_claims",
                            arguments={"query": "x", "days": 14},
                        )
                    ],
                )
            return ChatWithToolsResult(content="综合结论。", tool_calls=[])

        llm.chat_with_tools.side_effect = side_effect

        with patch("agent.research_agent.execute_tool", return_value="obs: empty"):
            agent = ResearchAgent(llm_client=llm, max_iterations=8)
            out = agent.run("问题", verbose=False)

        self.assertEqual(out, "综合结论。")
        self.assertGreaterEqual(llm.chat_with_tools.call_count, 2)

    def test_fallback_on_max_iterations(self):
        llm = MagicMock(spec=LLMClient)
        llm.chat_with_tools.return_value = ChatWithToolsResult(
            content="",
            tool_calls=[
                ToolCall(
                    id="t1",
                    name="search_claims",
                    arguments={"query": "a"},
                )
            ],
        )
        llm.chat.return_value = "兜底合成答案"

        with patch("agent.research_agent.execute_tool", return_value="x"):
            agent = ResearchAgent(llm_client=llm, max_iterations=2)
            out = agent.run("q", verbose=False)

        self.assertIn("兜底", out or "")
        llm.chat.assert_called()


if __name__ == "__main__":
    unittest.main()
