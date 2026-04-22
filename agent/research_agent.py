"""
Research Agent — ReAct loop with DeepSeek function calling over Twitter intel DB.
"""

from __future__ import annotations

import json
from typing import List, Optional

from agent.tools import TOOL_DEFINITIONS, execute_tool
from utils.llm_client import LLMClient


SYSTEM_PROMPT = """你是 AFI（Agent Frontier Intelligence）研究助手。
知识来源：从 Twitter 采集并入库的情报（结构化 claims、原始推文、周主题、周报）。
你的任务：根据用户问题，选择合适的工具检索数据库，综合后给出准确、有依据的中文回答。
规则：
- 优先用 search_claims 找观点，必要时 search_documents / get_document_detail 看原文。
- 需要宏观趋势时用 get_topic_trends；需要周报摘要时用 get_weekly_report。
- 信息足够时直接回答用户，不要无意义地重复调用工具。
- 回答中可简要说明依据（例如来自哪类数据），但不要编造数据库中不存在的内容。"""


class ResearchAgent:
    """ReAct-style agent with tool use (max iterations cap + fallback synthesis)."""

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: int = 8,
    ):
        self.llm = llm_client or LLMClient()
        self.max_iterations = max_iterations
        self.tools = TOOL_DEFINITIONS

    def run(self, question: str, verbose: bool = True) -> str:
        messages: List[dict] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": question.strip()},
        ]

        for step in range(self.max_iterations):
            result = self.llm.chat_with_tools(
                messages=messages,
                tools=self.tools,
                temperature=0.35,
            )

            if verbose and result.tool_calls:
                for tc in result.tool_calls:
                    print(f"  [agent step {step + 1}] tool={tc.name} args={tc.arguments}")

            if not result.has_tool_calls:
                text = (result.content or "").strip()
                if text:
                    return text
                # Empty content with no tools — nudge or fall through
                if step == self.max_iterations - 1:
                    break
                messages.append(
                    {
                        "role": "assistant",
                        "content": "请根据已有 observation 直接给出最终中文回答。",
                    }
                )
                continue

            # Append assistant message with tool_calls (OpenAI format)
            assistant_msg = {
                "role": "assistant",
                "content": result.content if result.content else None,
                "tool_calls": [
                    {
                        "id": tc.id or f"call_{step}_{i}",
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                        },
                    }
                    for i, tc in enumerate(result.tool_calls)
                ],
            }
            messages.append(assistant_msg)

            for i, tc in enumerate(result.tool_calls):
                tid = tc.id or f"call_{step}_{i}"
                obs = execute_tool(tc.name, tc.arguments)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tid,
                        "content": obs,
                    }
                )

        return self._synthesize_fallback(messages)

    def _synthesize_fallback(self, messages: List[dict]) -> str:
        """Last resort: ask model to answer from conversation without new tools."""
        tail = messages + [
            {
                "role": "user",
                "content": "请仅根据以上工具返回的内容，用中文给出最终回答；若信息不足请说明缺口。",
            }
        ]
        try:
            return self.llm.chat(tail, temperature=0.4).strip()
        except Exception as e:
            return f"无法生成回答（{e}）。请检查数据库是否有数据以及 DEEPSEEK_API_KEY 是否配置。"
