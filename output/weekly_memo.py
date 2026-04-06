"""
Weekly Frontier Memo Generator
Generates structured weekly memos from intelligence data
With fallback text for empty fields
"""

from typing import List, Dict
from datetime import date


class WeeklyMemoGenerator:
    """Generates weekly frontier intelligence memos."""

    # Fallback messages for empty fields
    FALLBACK_WEEKLY_SUMMARY = "本周未检测到重大进展。建议持续关注社区动态。"
    FALLBACK_TOPICS = "*本周未检测到新兴主题。*"
    FALLBACK_BUILDER_UPDATES = "*本周无重大构建者动态。*"
    FALLBACK_INSIGHTS = "*本周暂无深度洞察。*"
    FALLBACK_READING = "*暂无推荐阅读。*"
    FALLBACK_QUESTIONS = "*暂无待讨论问题。*"

    def generate(
        self,
        topics: List[Dict],
        builder_updates: List[Dict],
        insights: List[Dict],
        recommended_reading: List[Dict] = None,
        open_questions: List[Dict] = None,
        weekly_summary: str = None,
        topic_briefs: List[Dict] = None,
        deep_analysis: List[Dict] = None,
        trends: List[Dict] = None
    ) -> str:
        """
        Generate weekly frontier memo.

        Args:
            topics: List of topic dicts from FrontierTopicDetector
                Each dict should have: topic, signal_score, evidence_count
                Optional: key_people, description
            builder_updates: List of builder update dicts from BuilderProfiler
                Each dict should have: entity, activity
                Optional: key_people
            insights: List of evidence-backed insight dicts
                Each dict should have: insight, evidence (list of links)
                Optional: url, reason
            recommended_reading: List of recommended reading dicts
                Each dict should have: title, reason
                Optional: source
            open_questions: List of open question dicts
                Each dict should have: question, context
            weekly_summary: Summary paragraph for the week (A类洞察)
            topic_briefs: List of topic brief dicts (B类洞察)
                Each dict should have: topic, brief
            deep_analysis: List of deep analysis dicts (C类洞察)
                Each dict should have: topic, analysis
            trends: List of trend dicts from analyzer.detect_trends()
                Each dict has: topic, direction, change_pct, current_score, previous_score

        Returns:
            Formatted markdown memo string
        """
        today = date.today().strftime("%Y-%m-%d")
        trends = trends or []

        lines = []

        # Header with weekly summary
        if weekly_summary:
            lines.extend([
                f"# Agent Frontier Weekly — {today}",
                "",
                "## 每周总览",
                weekly_summary,
                "",
            ])
        else:
            lines.extend([
                f"# Agent Frontier Weekly — {today}",
                "",
                "## 每周总览",
                self.FALLBACK_WEEKLY_SUMMARY,
                "",
            ])

        # P1-4: Trend comparison section
        if trends:
            emerging = [t for t in trends if t.get("direction") == "emerging"]
            trending_up = [t for t in trends if t.get("direction") == "trending_up"]
            trending_down = [t for t in trends if t.get("direction") == "trending_down"]
            stable = [t for t in trends if t.get("direction") == "stable"]

            lines.append("## 本周 vs 上周趋势")
            if emerging:
                lines.append(f"**新出现**: {', '.join(t['topic'] for t in emerging)}")
            if trending_up:
                lines.append(f"**上升中**: {', '.join(f\"{t['topic']}(+{t.get('change_pct', 0):.0f}%)\" for t in trending_up)}")
            if trending_down:
                lines.append(f"**回落中**: {', '.join(f\"{t['topic']}({t.get('change_pct', 0):.0f}%)\" for t in trending_down)}")
            if stable:
                lines.append(f"**稳定**: {', '.join(t['topic'] for t in stable)}")
            lines.append("")

        lines.append("## Top Emerging Themes")

        if topics and len(topics) > 0:
            for i, topic in enumerate(topics, 1):
                topic_name = topic.get("topic", "Unknown")
                signal_score = topic.get("signal_score", 0.0)
                evidence_count = topic.get("evidence_count", 0)
                description = topic.get("description", "")
                key_people = topic.get("key_people", [])

                lines.append(f"{i}. {topic_name} — {signal_score:.2f} — {evidence_count} evidence")
                if description:
                    lines.append(f"   - {description}")
                if key_people:
                    people_str = ", ".join(key_people) if isinstance(key_people, list) else key_people
                    lines.append(f"   - 关键人物/团队: {people_str}")
                lines.append("")
        else:
            lines.append(self.FALLBACK_TOPICS)
            lines.append("")

        lines.append("## Key Builder Updates")
        if builder_updates and len(builder_updates) > 0:
            for update in builder_updates:
                entity = update.get("entity", "Unknown")
                activity = update.get("activity", "No activity reported")
                lines.append(f"- {entity}: {activity}")
            lines.append("")
        else:
            lines.append(self.FALLBACK_BUILDER_UPDATES)
            lines.append("")

        # 主题动态（B类洞察）
        if topic_briefs and len(topic_briefs) > 0:
            lines.append("")
            lines.append("## 主题动态")
            for brief in topic_briefs:
                lines.append(f"- **{brief['topic']}**: {brief['brief']}")
            lines.append("")
        else:
            lines.append("")

        # 深度分析（C类洞察）
        if deep_analysis and len(deep_analysis) > 0:
            lines.append("## 深度分析")
            for analysis in deep_analysis:
                lines.append(f"### {analysis['topic']}")
                lines.append(analysis.get("analysis", ""))
                lines.append("")
            lines.append("")

        lines.append("## Evidence-Backed Insights")
        if insights and len(insights) > 0:
            for insight_data in insights:
                insight_text = insight_data.get("insight", "No insight provided")
                evidence = insight_data.get("evidence", [])

                if evidence:
                    evidence_str = ", ".join(str(e) for e in evidence)
                    lines.append(f"- {insight_text}")
                    lines.append(f"  - Evidence: {evidence_str}")
                else:
                    lines.append(f"- {insight_text}")
            lines.append("")
        else:
            lines.append(self.FALLBACK_INSIGHTS)
            lines.append("")

        lines.append("## Recommended Reading")
        if recommended_reading and len(recommended_reading) > 0:
            for item in recommended_reading:
                title = item.get("title", "Untitled")
                reason = item.get("reason", "")
                source = item.get("source", "")
                lines.append(f"- **{title}**")
                if reason:
                    lines.append(f"  - {reason}")
                if source and source != "Generated insight":
                    lines.append(f"  - Source: {source}")
        else:
            lines.append(self.FALLBACK_READING)
        lines.append("")

        lines.append("## Open Questions / Debates")
        if open_questions and len(open_questions) > 0:
            for q in open_questions:
                question = q.get("question", "")
                context = q.get("context", "")
                lines.append(f"- {question}")
                if context:
                    lines.append(f"  - Context: {context}")
        else:
            lines.append(self.FALLBACK_QUESTIONS)
        lines.append("")

        return "\n".join(lines)
