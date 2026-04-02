# AFI 双系统架构实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 AFI 双系统架构，将 Intelligence System（数据/置信度）和 Insight Generation System（LLM文本洞察）分离，生成三层洞察文本。

**Architecture:** 双系统分离设计：
- Intelligence System：数据收集、结构化、置信度评估（确定性规则）
- Insight Generation System：读取结构化数据 → LLM 分析 → 文本洞察（创意生成）
- 新增 pipeline 节点 `generate_insights` 在 analyze 之后、output 之前

**Tech Stack:** Python, LangGraph, DeepSeek LLM, PostgreSQL

---

## 文件变更总览

| 文件 | 操作 | 说明 |
|------|------|------|
| `analysis/analyzer.py` | 新增 | TopicAnalyzer 类，替代简单统计 |
| `analysis/builder_profiler.py` | 保留 | 小幅优化 |
| `analysis/evolution_tracker.py` | 修改 | 简化为只做趋势检测 |
| `insight_generator.py` | 新增 | InsightGenerator 类，LLM 洞察生成 |
| `pipeline/nodes.py` | 修改 | 升级 analyze_node，新增 generate_insights_node |
| `pipeline/workflow.py` | 修改 | 添加 generate_insights 节点 |
| `output/weekly_memo.py` | 修改 | 支持新输出格式 |
| `tests/test_analyzer.py` | 新增 | TopicAnalyzer 测试 |
| `tests/test_insight_generator.py` | 新增 | InsightGenerator 测试 |

---

## Task 1: 创建 `analysis/analyzer.py`

**Files:**
- Create: `analysis/analyzer.py`
- Create: `tests/test_analyzer.py`

- [ ] **Step 1: 写测试**

```python
# tests/test_analyzer.py
from analysis.analyzer import TopicAnalyzer

def test_correlate_claims_with_topics():
    analyzer = TopicAnalyzer()
    topics = [{"topic": "agent", "signal_score": 0.9}]
    claims = [
        {"subject": "OpenAI", "predicate": "released", "content": "OpenAI released agent SDK", "topic_candidates": ["agent"]},
        {"subject": "Anthropic", "predicate": "announced", "content": "Anthropic announced agent features", "topic_candidates": ["agent"]}
    ]
    result = analyzer.correlate_claims_with_topics(topics, claims)
    assert "agent" in result
    assert len(result["agent"]) == 2

def test_aggregate_claims():
    analyzer = TopicAnalyzer()
    claims = [
        {"subject": "OpenAI", "predicate": "released", "content": "OpenAI released agent SDK", "evidence_links": ["doc1"]},
        {"subject": "OpenAI", "predicate": "released", "content": "OpenAI released agent SDK", "evidence_links": ["doc2"]}
    ]
    result = analyzer.aggregate_claims(claims)
    assert len(result) == 1
    assert result[0]["count"] == 2
    assert result[0]["evidence_count"] == 2

def test_calculate_topic_scores():
    analyzer = TopicAnalyzer()
    topics = [{"topic": "agent", "signal_score": 0.5}]
    claims = [{"subject": "OpenAI", "content": "OpenAI released agent", "topic_candidates": ["agent"], "novelty": "new"}]
    docs = [{"doc_id": "doc1", "signal_score": 0.8}]
    result = analyzer.calculate_topic_scores(topics, claims, docs)
    assert result[0]["topic"] == "agent"
    assert result[0]["signal_score"] > 0.5  # boosted by claims

def test_detect_trends():
    analyzer = TopicAnalyzer()
    current = [{"topic": "mcp", "signal_score": 0.9}]
    previous = [{"topic": "mcp", "signal_score": 0.5}]
    result = analyzer.detect_trends(current, previous)
    mcp_trend = next(t for t in result if t["topic"] == "mcp")
    assert mcp_trend["direction"] == "trending_up"
    assert mcp_trend["change_pct"] == 80
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd agent-frontier-intelligence && python -m pytest tests/test_analyzer.py -v`
Expected: FAIL - ModuleNotFoundError

- [ ] **Step 3: 实现 TopicAnalyzer**

```python
# analysis/analyzer.py
from typing import List, Dict, Optional
from collections import Counter

class TopicAnalyzer:
    """Intelligence System 的分析模块 - 关联、聚合、评分、趋势"""

    def correlate_claims_with_topics(self, topics: List[Dict], claims: List[Dict]) -> Dict[str, List[Dict]]:
        """把 claims 归到对应 topic 下"""
        topic_claims = {t["topic"]: [] for t in topics}
        topic_lower = {t["topic"].lower(): t["topic"] for t in topics}

        for claim in claims:
            claim_topics = claim.get("topic_candidates", [])
            claim_text = claim.get("content", "").lower()

            for ct in claim_topics:
                if ct in topic_lower:
                    topic_claims[topic_lower[ct]].append(claim)

            for t_lower, t_orig in topic_lower.items():
                if t_lower in claim_text:
                    if claim not in topic_claims[t_orig]:
                        topic_claims[t_orig].append(claim)

        return topic_claims

    def aggregate_claims(self, claims: List[Dict]) -> List[Dict]:
        """合并相似 claims，统计出现次数"""
        seen = {}
        for claim in claims:
            key = (claim.get("subject", ""), claim.get("predicate", ""), claim.get("content", ""))
            if key not in seen:
                seen[key] = {
                    **claim,
                    "count": 1,
                    "evidence_count": len(claim.get("evidence_links", []))
                }
            else:
                seen[key]["count"] += 1
                seen[key]["evidence_count"] += len(claim.get("evidence_links", []))

        return list(seen.values())

    def calculate_topic_scores(self, topics: List[Dict], claims: List[Dict], docs: List[Dict]) -> List[Dict]:
        """综合计算 topic 信号分（doc_score → claim_score → topic_score）"""
        doc_scores = {d["doc_id"]: d.get("signal_score", 0.5) for d in docs}

        claim_topic_scores = Counter()
        for claim in claims:
            weight = claim.get("count", 1)
            novelty = claim.get("novelty", "established")
            novelty_multiplier = {"new": 1.5, "evolving": 1.2, "established": 1.0}.get(novelty, 1.0)

            for topic in claim.get("topic_candidates", []):
                claim_topic_scores[topic] += weight * novelty_multiplier

        result = []
        for topic in topics:
            topic_name = topic["topic"]
            base_score = topic.get("signal_score", 0.5)
            claim_boost = claim_topic_scores.get(topic_name, 0) * 0.1
            final_score = min(1.0, base_score + claim_boost)

            result.append({
                **topic,
                "signal_score": round(final_score, 2),
                "claims_count": claim_topic_scores.get(topic_name, 0)
            })

        return sorted(result, key=lambda x: x["signal_score"], reverse=True)

    def detect_trends(self, current: List[Dict], previous: List[Dict]) -> List[Dict]:
        """比较上周数据，判断趋势"""
        prev_scores = {t["topic"]: t.get("signal_score", 0) for t in previous}

        trends = []
        for topic in current:
            topic_name = topic["topic"]
            curr_score = topic.get("signal_score", 0)
            prev_score = prev_scores.get(topic_name, 0)

            if topic_name not in prev_scores:
                direction = "emerging"
                change_pct = 100
            elif prev_score == 0:
                direction = "emerging"
                change_pct = 100
            else:
                change_pct = ((curr_score - prev_score) / prev_score) * 100
                if change_pct > 20:
                    direction = "trending_up"
                elif change_pct < -20:
                    direction = "trending_down"
                else:
                    direction = "stable"

            trends.append({
                "topic": topic_name,
                "direction": direction,
                "change_pct": round(change_pct, 1),
                "current_score": curr_score,
                "previous_score": prev_score
            })

        return trends
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd agent-frontier-intelligence && python -m pytest tests/test_analyzer.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: 提交**

```bash
git add analysis/analyzer.py tests/test_analyzer.py
git commit -m "feat: add TopicAnalyzer for Intelligence System analysis"
```

---

## Task 2: 创建 `insight_generator.py`

**Files:**
- Create: `insight_generator.py` (在项目根目录)
- Create: `tests/test_insight_generator.py`

- [ ] **Step 1: 写测试**

```python
# tests/test_insight_generator.py
import sys
sys.path.insert(0, ".")
from insight_generator import InsightGenerator, LLMClient

def test_llm_client_initialization():
    client = LLMClient(provider="deepseek")
    assert client.provider == "deepseek"

def test_insight_generator_initialization():
    generator = InsightGenerator(llm_client=LLMClient())
    assert generator.llm is not None

def test_generate_topic_briefs_structure():
    """测试 B 类洞察返回正确结构"""
    generator = InsightGenerator(llm_client=LLMClient())
    topics = [{"topic": "agent", "signal_score": 0.9, "evidence_count": 10}]
    topic_claims = {"agent": []}
    # 不调用 LLM，只测结构
    briefs = generator.generate_topic_briefs.__wrapped__(generator, topics, topic_claims)
    assert isinstance(briefs, list)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd agent-frontier-intelligence && python -m pytest tests/test_insight_generator.py -v`
Expected: FAIL - ModuleNotFoundError

- [ ] **Step 3: 实现 LLMClient 和 InsightGenerator**

```python
# insight_generator.py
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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd agent-frontier-intelligence && python -m pytest tests/test_insight_generator.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add insight_generator.py tests/test_insight_generator.py
git commit -m "feat: add InsightGenerator for LLM-based text insights"
```

---

## Task 3: 更新 `analysis/evolution_tracker.py`

**Files:**
- Modify: `analysis/evolution_tracker.py`

**改动：** 简化为只做趋势检测，移除洞察生成相关方法（已迁移到 insight_generator）

- [ ] **Step 1: 查看当前实现**

读取 `analysis/evolution_tracker.py` 确认需要移除的方法

- [ ] **Step 2: 更新模块**

移除 `generate_topic_insights` 方法（已迁移），保留：
- `track_topic_evolution`
- `generate_recommended_reading`
- `generate_open_questions`

- [ ] **Step 3: 提交**

```bash
git add analysis/evolution_tracker.py
git commit -m "refactor: simplify EvolutionTracker, move insights to InsightGenerator"
```

---

## Task 4: 更新 `pipeline/nodes.py`

**Files:**
- Modify: `pipeline/nodes.py`

- [ ] **Step 1: 更新导入**

```python
from analysis.analyzer import TopicAnalyzer
from analysis.builder_profiler import BuilderProfiler
from insight_generator import InsightGenerator, LLMClient
```

- [ ] **Step 2: 重写 analyze_node**

```python
def analyze_node(state: AFIState) -> AFIState:
    """分析节点 - 关联、聚合、评分、趋势检测"""
    docs = state.get("normalized_docs", [])
    claims = state.get("extracted_claims", [])
    frontier_topics = state.get("frontier_topics", [])

    # 如果没有 frontier_topics，从 docs 生成
    if not frontier_topics:
        detector = FrontierTopicDetector()
        frontier_topics = detector.detect(docs, top_n=10)

    analyzer = TopicAnalyzer()

    # 关联 claims ↔ topics
    topic_claims = analyzer.correlate_claims_with_topics(frontier_topics, claims)

    # 聚合相似 claims
    aggregated_claims = analyzer.aggregate_claims(claims)

    # 计算 topic 信号分
    topic_scores = analyzer.calculate_topic_scores(frontier_topics, aggregated_claims, docs)

    # 趋势检测（previous 从 state 获取，暂时用空列表）
    previous_topics = state.get("previous_topic_scores", [])
    trends = analyzer.detect_trends(topic_scores, previous_topics)

    # Builder updates
    profiler = BuilderProfiler()
    builder_updates = profiler.get_builder_updates(docs, top_n=10)

    return {
        "frontier_topics": topic_scores,
        "topic_claims": topic_claims,
        "aggregated_claims": aggregated_claims,
        "trends": trends,
        "builder_updates": builder_updates,
        "status": "analyzed"
    }
```

- [ ] **Step 3: 新增 generate_insights_node**

```python
def generate_insights_node(state: AFIState) -> AFIState:
    """洞察生成节点 - LLM 生成三层洞察"""
    generator = InsightGenerator(llm_client=LLMClient())

    topics = state.get("frontier_topics", [])
    trends = state.get("trends", [])
    builder_updates = state.get("builder_updates", [])
    topic_claims = state.get("topic_claims", {})
    aggregated_claims = state.get("aggregated_claims", [])
    docs = state.get("normalized_docs", [])

    # A类：每周总览
    weekly_summary = generator.generate_weekly_summary(
        topics, trends, builder_updates, aggregated_claims[:10]
    )

    # B类：主题摘要
    topic_briefs = generator.generate_topic_briefs(topics, topic_claims)

    # C类：深度分析（只对 top 3）
    deep_analysis = generator.generate_deep_analysis(topics[:3], topic_claims, docs)

    return {
        "weekly_summary": weekly_summary,
        "topic_briefs": topic_briefs,
        "deep_analysis": deep_analysis,
        "status": "insights_generated"
    }
```

- [ ] **Step 4: 更新 output_node**

```python
def output_node(state: AFIState) -> AFIState:
    """输出节点 - 生成周报"""
    memo_gen = WeeklyMemoGenerator()

    # 提取 EvolutionTracker 的推荐阅读和开放问题
    tracker = EvolutionTracker()
    recommended_reading = tracker.generate_recommended_reading(
        state.get("frontier_topics", []),
        state.get("normalized_docs", []),
        top_n=5
    )
    open_questions = tracker.generate_open_questions(
        state.get("aggregated_claims", []),
        state.get("frontier_topics", [])
    )

    memo = memo_gen.generate(
        topics=state.get("frontier_topics", []),
        builder_updates=state.get("builder_updates", []),
        insights=[],  # 兼容旧格式
        recommended_reading=recommended_reading,
        open_questions=open_questions,
        weekly_summary=state.get("weekly_summary", ""),
        topic_briefs=state.get("topic_briefs", []),
        deep_analysis=state.get("deep_analysis", [])
    )

    return {
        "weekly_memo": memo,
        "status": "completed"
    }
```

- [ ] **Step 5: 添加 EvolutionTracker 导入**

```python
from analysis.evolution_tracker import EvolutionTracker
```

- [ ] **Step 6: 提交**

```bash
git add pipeline/nodes.py
git commit -m "feat: add generate_insights_node and integrate InsightGenerator"
```

---

## Task 5: 更新 `pipeline/workflow.py`

**Files:**
- Modify: `pipeline/workflow.py`

- [ ] **Step 1: 更新导入**

```python
from pipeline.nodes import (collect_node, normalize_node, extract_node,
                            analyze_node, generate_insights_node, output_node)
```

- [ ] **Step 2: 添加 generate_insights 节点**

```python
workflow.add_node("generate_insights", generate_insights_node)
```

- [ ] **Step 3: 更新边顺序**

```python
workflow.add_edge("collect", "normalize")
workflow.add_edge("normalize", "extract")
workflow.add_edge("extract", "analyze")
workflow.add_edge("analyze", "generate_insights")
workflow.add_edge("generate_insights", "output")
workflow.add_edge("output", END)
```

- [ ] **Step 4: 提交**

```bash
git add pipeline/workflow.py
git commit -m "feat: add generate_insights node to pipeline workflow"
```

---

## Task 6: 更新 `output/weekly_memo.py`

**Files:**
- Modify: `output/weekly_memo.py`

- [ ] **Step 1: 更新 generate 方法签名**

```python
def generate(
    self,
    topics: List[Dict],
    builder_updates: List[Dict],
    insights: List[Dict],
    recommended_reading: List[Dict] = None,
    open_questions: List[Dict] = None,
    weekly_summary: str = None,
    topic_briefs: List[Dict] = None,
    deep_analysis: List[Dict] = None
) -> str:
```

- [ ] **Step 2: 在方法开头添加新章节输出**

在 "## Top Emerging Themes" 之前添加：

```python
lines = []

if weekly_summary:
    lines.extend([
        f"# Agent Frontier Weekly — {today}",
        "",
        "## 每周总览",
        weekly_summary,
        "",
    ])
else:
    lines.append(f"# Agent Frontier Weekly — {today}")
    lines.append("")
```

- [ ] **Step 3: 在 Top Emerging Themes 之后添加新章节**

在 "## Key Builder Updates" 之前添加：

```python
# 每周总览已在上方

lines.append("## Top Emerging Themes")
# ... 现有代码 ...

# 新增：主题动态（B类洞察）
if topic_briefs:
    lines.append("")
    lines.append("## 主题动态")
    for brief in topic_briefs:
        lines.append(f"- **{brief['topic']}**: {brief['brief']}")
    lines.append("")
else:
    lines.append("")
    lines.append("## 主题动态")
    lines.append("*No topic briefs available.*")
    lines.append("")

# 新增：深度分析（C类洞察）
if deep_analysis:
    lines.append("## 深度分析")
    for analysis in deep_analysis:
        lines.append(f"### {analysis['topic']}")
        lines.append(analysis.get("analysis", ""))
        lines.append("")
    lines.append("")
```

- [ ] **Step 4: 移除旧的 "Evidence-Backed Insights" 章节**

因为 B类洞察（topic_briefs）已经替代了这个功能

- [ ] **Step 5: 提交**

```bash
git add output/weekly_memo.py
git commit -m "feat: update WeeklyMemoGenerator for new insight structure"
```

---

## Task 7: 端到端测试

**Files:**
- None (运行现有命令)

- [ ] **Step 1: 运行完整 pipeline**

```bash
conda activate report_gen
cd agent-frontier-intelligence
python run.py weekly 2>&1
```

- [ ] **Step 2: 验证输出包含三层洞察**

检查输出是否包含：
- "## 每周总览" - A类洞察
- "## 主题动态" - B类洞察（每Topic一句）
- "## 深度分析" - C类洞察（Top 3 各一段）
- "## Key Builder Updates" - 保持不变
- "## 推荐阅读" - 保持不变

---

## Task 8: 清理和优化

**根据测试结果决定是否需要**

可能需要：
- 调整 LLM temperature
- 优化 prompt
- 添加错误处理（LLM 调用失败时的 fallback）
- 优化输出格式

---

## 实现顺序

1. Task 1: `analysis/analyzer.py` - Intelligence System 分析逻辑
2. Task 2: `insight_generator.py` - Insight Generation System
3. Task 3: `analysis/evolution_tracker.py` - 简化
4. Task 4: `pipeline/nodes.py` - 节点改造
5. Task 5: `pipeline/workflow.py` - 工作流改造
6. Task 6: `output/weekly_memo.py` - 输出格式更新
7. Task 7: 端到端测试
8. Task 8: 清理优化（按需）
