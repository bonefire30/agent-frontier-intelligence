"""
Insight Generation System - LLM-based text insights generator
"""
import os
import json
from typing import List, Dict, Optional

class LLMClient:
    """LLM Client - Supports DeepSeek and OpenAI providers"""

    def __init__(self, provider: str = "deepseek", model: str = None):
        self.provider = provider.lower()

        if self.provider == "deepseek":
            self.model = model or "deepseek-chat"
            self.api_key = os.getenv("DEEPSEEK_API_KEY", "")
            self.base_url = "https://api.deepseek.com"
        else:
            self.model = model or "gpt-4o-mini"
            self.api_key = os.getenv("OPENAI_API_KEY", "")
            self.base_url = "https://api.openai.com/v1"

    def chat(self, messages: list, temperature: float = 0.7) -> str:
        """Call LLM."""
        try:
            if self.provider == "deepseek":
                return self._call_deepseek(messages, temperature)
            else:
                return self._call_openai(messages, temperature)
        except Exception as e:
            return f"[LLM Error: {e}]"

    def _call_deepseek(self, messages: list, temperature: float) -> str:
        """Call DeepSeek API"""
        import requests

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
            return json_data["choices"][0]["message"]["content"]
        else:
            raise Exception(f"API error: {response.status_code}")

    def _call_openai(self, messages: list, temperature: float) -> str:
        """Call OpenAI API"""
        from openai import OpenAI
        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        response = client.chat.completions.create(
            model=self.model, messages=messages, temperature=temperature
        )
        return response.choices[0].message.content


class InsightGenerator:
    """用 LLM 生成三类洞察: A每周总览, B主题摘要, C深度分析"""

    SUMMARY_PROMPT = """你是 AI Agent 领域的情报分析师。本周数据：

主题排行：{topics}
趋势变化：{trends}
Builder动态：{builder_updates}
高置信度发现：{top_claims}

请生成3-5句话的每周总览，要求：
1. 指出本周最值得关注的趋势
2. 提到关键选手的关键动作
3. 指出可能的下一个热点

输出格式：纯文本，直接写，不要列表。"""

    BRIEF_PROMPT = """Topic: {topic_name}
信号分数: {signal_score}
相关发现数: {claims_count}
来源数量: {evidence_count}

生成一句话摘要，说明这个 Topic 本周的动态。简洁、有洞察力。
输出格式：纯文本，一句话。"""

    DEEP_PROMPT = """深度分析 Topic: {topic_name}

背景：{topic_description}
相关Claims：{claims_text}
关键证据数：{evidence_count}
趋势：{trend}

请写一段200-300字的深度分析，包含：
- 现状：本周发生了什么
- 驱动因素：为什么这个趋势出现
- 风险/机会：可能的发展方向
- 关键问题：值得关注的不确定因素

输出：结构化段落文本，不要列表。"""

    def __init__(self, llm_client: LLMClient = None):
        self.llm = llm_client if llm_client is not None else LLMClient()

    def generate_weekly_summary(self, topics: List[Dict], trends: List[Dict],
                               builder_updates: List[Dict], top_claims: List[Dict]) -> str:
        """A类洞察：每周总览（3-5句话）"""
        topics_str = ", ".join([f"{t['topic']}({t.get('signal_score', 0):.2f})" for t in topics[:5]])
        trends_str = ", ".join([f"{t['topic']}: {t['direction']}" for t in trends[:5]])
        updates_str = ", ".join([f"{u.get('entity', 'Unknown')}: {u.get('activity', '')}" for u in builder_updates[:5]])
        claims_str = "; ".join([c.get("content", "")[:100] for c in top_claims[:5]])

        prompt = self.SUMMARY_PROMPT.format(
            topics=topics_str,
            trends=trends_str,
            builder_updates=updates_str,
            top_claims=claims_str
        )

        response = self.llm.chat([{"role": "user", "content": prompt}], temperature=0.7)
        return response.strip()

    def generate_topic_briefs(self, topics: List[Dict],
                             topic_claims: Dict[str, List[Dict]]) -> List[Dict]:
        """B类洞察：每个 Topic 一句摘要"""
        briefs = []
        for topic in topics[:10]:
            topic_name = topic["topic"]
            claims = topic_claims.get(topic_name, [])
            claims_count = len(claims)

            prompt = self.BRIEF_PROMPT.format(
                topic_name=topic_name,
                signal_score=topic.get("signal_score", 0),
                claims_count=claims_count,
                evidence_count=topic.get("evidence_count", 0)
            )

            response = self.llm.chat([{"role": "user", "content": prompt}], temperature=0.5)
            briefs.append({
                "topic": topic_name,
                "brief": response.strip()
            })

        return briefs

    def generate_deep_analysis(self, topics: List[Dict], topic_claims: Dict[str, List[Dict]],
                              docs: List[Dict]) -> List[Dict]:
        """C类洞察：Top 3 Topics 深度分析（200-300字结构化段落）"""
        deep_analyses = []
        for topic in topics[:3]:
            topic_name = topic["topic"]
            claims = topic_claims.get(topic_name, [])
            claims_text = "; ".join([c.get("content", "")[:150] for c in claims[:10]])
            trend = topic.get("trend", "stable")

            prompt = self.DEEP_PROMPT.format(
                topic_name=topic_name,
                topic_description=f"{topic_name} is a key topic in agent engineering",
                claims_text=claims_text or "No specific claims found",
                evidence_count=topic.get("evidence_count", 0),
                trend=trend
            )

            response = self.llm.chat([{"role": "user", "content": prompt}], temperature=0.7)
            deep_analyses.append({
                "topic": topic_name,
                "analysis": response.strip(),
                "signal_score": topic.get("signal_score", 0)
            })

        return deep_analyses