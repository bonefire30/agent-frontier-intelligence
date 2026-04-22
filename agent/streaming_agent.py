"""
Streaming Research Agent — yields SSE-formatted chunks for each ReAct step.
"""

from __future__ import annotations

import json
from typing import Generator, List, Optional

from agent.research_agent import SYSTEM_PROMPT, ResearchAgent
from agent.tools import execute_tool
from utils.llm_client import LLMClient


def format_sse(event_name: str, data: dict) -> str:
    """Format one Server-Sent Event chunk (UTF-8 safe)."""
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event_name}\ndata: {payload}\n\n"


class StreamingResearchAgent(ResearchAgent):
    """
    Same ReAct loop as ResearchAgent.run, but yields SSE strings for web UI.
    """

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: int = 8,
        observation_max_chars: int = 2000,
    ):
        super().__init__(llm_client=llm_client, max_iterations=max_iterations)
        self.observation_max_chars = observation_max_chars

    def stream(self, question: str) -> Generator[str, None, None]:
        """
        Generator yielding SSE chunks: event `step` (JSON body) and final `done`.
        """
        messages: List[dict] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": question.strip()},
        ]
        tools_used: List[str] = []
        last_step = 0

        for step in range(self.max_iterations):
            last_step = step + 1
            try:
                result = self.llm.chat_with_tools(
                    messages=messages,
                    tools=self.tools,
                    temperature=0.35,
                )
            except Exception as e:
                yield format_sse(
                    "step",
                    {"type": "error", "step": last_step, "message": str(e)},
                )
                yield format_sse(
                    "done",
                    {
                        "type": "done",
                        "total_steps": last_step,
                        "tools_used": list(dict.fromkeys(tools_used)),
                        "error": str(e),
                    },
                )
                return

            if result.content:
                yield format_sse(
                    "step",
                    {
                        "type": "thinking",
                        "step": last_step,
                        "content": result.content,
                    },
                )

            if not result.has_tool_calls:
                text = (result.content or "").strip()
                if text:
                    yield format_sse("step", {"type": "answer", "content": text})
                    yield format_sse(
                        "done",
                        {
                            "type": "done",
                            "total_steps": last_step,
                            "tools_used": list(dict.fromkeys(tools_used)),
                        },
                    )
                    return
                if step == self.max_iterations - 1:
                    break
                messages.append(
                    {
                        "role": "assistant",
                        "content": "请根据已有 observation 直接给出最终中文回答。",
                    }
                )
                continue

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
                yield format_sse(
                    "step",
                    {
                        "type": "tool_call",
                        "step": last_step,
                        "tool": tc.name,
                        "args": tc.arguments,
                    },
                )
                tools_used.append(tc.name)
                obs = execute_tool(tc.name, tc.arguments)
                if len(obs) > self.observation_max_chars:
                    obs = obs[: self.observation_max_chars] + "\n...(truncated)"
                yield format_sse(
                    "step",
                    {
                        "type": "observation",
                        "step": last_step,
                        "tool": tc.name,
                        "content": obs,
                    },
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tid,
                        "content": obs,
                    }
                )

        try:
            answer = self._synthesize_fallback(messages)
        except Exception as e:
            yield format_sse(
                "step",
                {"type": "error", "step": last_step, "message": str(e)},
            )
            yield format_sse(
                "done",
                {
                    "type": "done",
                    "total_steps": last_step,
                    "tools_used": list(dict.fromkeys(tools_used)),
                    "error": str(e),
                },
            )
            return

        yield format_sse("step", {"type": "answer", "content": answer})
        yield format_sse(
            "done",
            {
                "type": "done",
                "total_steps": last_step,
                "tools_used": list(dict.fromkeys(tools_used)),
            },
        )
