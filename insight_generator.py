"""
Insight Generation System - LLM-based text insights generator
Uses shared LLMClient from utils
"""
import os
import sys
from typing import List, Dict, Optional

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(__file__))
try:
    from config import DEEPSEEK_API_KEY, LLM_CONFIG
except ImportError:
    DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
    LLM_CONFIG = {}

# Import shared LLM client with retry and backoff
from utils.llm_client import LLMClient


class InsightGenerator:
    """用 LLM 生成三类洞察: A每周总览, B主题摘要, C深度分析"""

    SUMMARY_PROMPT = """你是 AI Agent 领域的情报分析师。本周数据：

主题排行：{topics}
趋势变化：{trends}
Builder动态：{builder_updates}
具体发现（主语+谓语）：
{top_claims}

请根据以上"具体发现"合成3-5句话的每周总览，要求：
1. 指出本周最值得关注的趋势，引用具体的主语和动作
2. 提到关键选手的关键动作（如推出了什么工具、发布了什么框架）
3. 指出下一个最值得工程师/开发者关注的方向（工程增效 or 学习价值高的）

输出格式：纯文本，直接写。不要列表。用中文。"""

    BRIEF_PROMPT = """Topic: {topic_name}
信号分数: {signal_score}
相关Claims数: {claims_count}
来源数量: {evidence_count}

本周具体发现：
{claims_text}

生成一句话摘要，说明这个 Topic 本周的动态。

要求：
1. 说明这个 Topic 本周发生了什么（具体的主语+动作）
2. 指出这对工程师/开发者有什么直接价值（工程增效 or 学习收益）

输出格式：纯文本，一句话，同时包含以上两点。用中文。"""

    DEEP_PROMPT = """深度分析 Topic: {topic_name}

背景：{topic_description}
相关Claims：{claims_text}
关键证据数：{evidence_count}
趋势：{trend}

{evidence_section}

请写一段200-300字的深度分析，包含：
- 现状：本周发生了什么，具体是谁（哪个团队/项目）做了什么
- 驱动因素：为什么这个趋势出现
- 工程价值：这个进展对工程师有什么直接帮助（能省多少代码/减少多少复杂性/解决什么痛点）
- 个人学习价值：是否值得投入学习，收益是什么
- 关键问题：值得关注的不确定因素

输出：结构化段落文本，不要列表。用中文。"""

    def __init__(self, llm_client: LLMClient = None):
        self.llm = llm_client if llm_client is not None else LLMClient()

    def generate_weekly_summary(self, topics: List[Dict], trends: List[Dict],
                               builder_updates: List[Dict], top_claims: List[Dict]) -> str:
        """A类洞察：每周总览（3-5句话）"""
        topics_str = ", ".join([f"{t['topic']}({t.get('signal_score', 0):.2f})" for t in topics[:5]])
        trends_str = ", ".join([f"{t['topic']}: {t['direction']}" for t in trends[:5]])
        updates_str = ", ".join([f"{u.get('entity', 'Unknown')}: {u.get('activity', '')}" for u in builder_updates[:5]])
        # Pass structured claims with subject + predicate分离 so LLM can synthesize specific insights
        claims_str = "\n".join([
            f"- {c.get('subject', '?')}：{c.get('predicate', '?')}. {c.get('content', '')}"
            for c in top_claims[:8] if c.get('subject')
        ])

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

            # Build claims text from top claims (with subject+predicate for specificity)
            claims_text_lines = []
            for c in claims[:8]:  # Top 8 claims per topic
                subject = c.get("subject", "?")
                predicate = c.get("predicate", "?")
                content = c.get("content", "")
                if subject and subject != "?":
                    claims_text_lines.append(f"- {subject}：{predicate}。{content[:100]}")
                elif content:
                    claims_text_lines.append(f"- {content[:120]}")

            claims_text = "\n".join(claims_text_lines) if claims_text_lines else "（无具体发现）"

            prompt = self.BRIEF_PROMPT.format(
                topic_name=topic_name,
                signal_score=topic.get("signal_score", 0),
                claims_count=claims_count,
                evidence_count=topic.get("evidence_count", 0),
                claims_text=claims_text
            )

            response = self.llm.chat([{"role": "user", "content": prompt}], temperature=0.5)
            briefs.append({
                "topic": topic_name,
                "brief": response.strip()
            })

        return briefs

    def _build_topic_description(self, topic_name: str, claims: List[Dict]) -> str:
        """
        Dynamically generate a topic description from the claims.

        Extracts key subjects, predicates, and patterns to give the LLM
        actual context about this topic rather than a generic placeholder.

        Args:
            topic_name: Name of the topic
            claims: List of claims for this topic

        Returns:
            A paragraph describing what this topic is about, synthesized from claims
        """
        if not claims:
            return f"{topic_name} is a key topic in agent engineering."

        # Extract unique subjects and predicates to understand what this topic is about
        subjects = list(dict.fromkeys(
            c.get("subject", "") for c in claims[:20] if c.get("subject")
        ))
        predicates = list(dict.fromkeys(
            c.get("predicate", "") for c in claims[:20] if c.get("predicate")
        ))

        subjects_str = "、".join(subjects[:5]) if subjects else "various teams"
        predicates_str = "、".join(predicates[:5]) if predicates else "made significant moves"

        prompt = f"""Given these claims about the topic "{topic_name}":

Claims:
{chr(10).join(f"- {c.get('subject', '?')}: {c.get('predicate', '?')}. {c.get('content', '')[:200]}" for c in claims[:10])}

Generate a 2-sentence topic description that:
1. Explains what "{topic_name}" is about (what it refers to, who is involved)
2. Identifies the key activity pattern (what are teams/projects doing with this)

Write in Chinese. Be specific, not generic. Focus on concrete facts from the claims above.
Do not use generic phrases like "is a key topic in agent engineering".
"""
        description = self.llm.chat([{"role": "user", "content": prompt}], temperature=0.5)
        return description.strip()

    def _build_evidence_snippets(self, claims: List[Dict], top_n: int = 3) -> str:
        """
        Extract top raw content snippets from claims to serve as evidence.

        Args:
            claims: List of claims, some with raw_content attached
            top_n: Number of evidence snippets to return

        Returns:
            String of top evidence snippets
        """
        snippets = []
        for claim in claims[:15]:  # Scan top 15 claims
            raw = claim.get("raw_content", "")
            if raw and len(raw) > 20:
                # Truncate to ~200 chars for context
                snippet = raw[:200].strip()
                if snippet not in snippets:  # Dedupe
                    snippets.append(snippet)
            if len(snippets) >= top_n:
                break

        if not snippets:
            return ""

        snippets_str = "\n".join(
            f"[{i+1}] {s}..." for i, s in enumerate(snippets)
        )
        return f"\n关键原文片段：\n{snippets_str}\n"

    def generate_deep_analysis(self, topics: List[Dict], topic_claims: Dict[str, List[Dict]],
                              docs: List[Dict]) -> List[Dict]:
        """C类洞察：Top 3 Topics 深度分析（200-300字结构化段落）"""
        deep_analyses = []
        for topic in topics[:3]:
            topic_name = topic["topic"]
            claims = topic_claims.get(topic_name, [])

            # P1-2: Dynamic topic_description from claims (not hardcoded)
            topic_description = self._build_topic_description(topic_name, claims)

            # P1-1: Attach top 3 raw_content snippets as evidence
            evidence_snippets = self._build_evidence_snippets(claims)
            claims_text = "; ".join([c.get("content", "")[:150] for c in claims[:10]])
            trend = topic.get("trend", "stable")
            evidence_section = evidence_snippets if evidence_snippets else "(无原文片段)"

            prompt = self.DEEP_PROMPT.format(
                topic_name=topic_name,
                topic_description=topic_description,
                claims_text=claims_text or "No specific claims found",
                evidence_count=topic.get("evidence_count", 0),
                trend=trend,
                evidence_section=evidence_section,
            )

            response = self.llm.chat([{"role": "user", "content": prompt}], temperature=0.7)
            deep_analyses.append({
                "topic": topic_name,
                "analysis": response.strip(),
                "signal_score": topic.get("signal_score", 0),
                "topic_description": topic_description,  # Store for debugging/transparency
            })

        return deep_analyses
