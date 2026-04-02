# AFI 双系统架构设计

## 1. 架构总览

```
┌─────────────────────────────────────────────────────────┐
│                    RAW DATA (GitHub)                    │
└─────────────────────┬───────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────┐
│              INTELLIGENCE SYSTEM                        │
│  collect → normalize → extract → analyze               │
│                                                          │
│  职责：数据收集、可信度评估、结构化                      │
│  输出：topics[], claims[], entities[], scores{}          │
└─────────────────────┬───────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────┐
│            INSIGHT GENERATION SYSTEM                    │
│  insight_generator.py (NEW)                              │
│                                                          │
│  职责：读取结构化数据 → LLM分析 → 文本洞察              │
│  输出：summary (A), topic_briefs (B), deep_analysis (C) │
└─────────────────────────────────────────────────────────┘
```

## 2. 两系统边界

| 系统 | 职责 | 规则类型 | LLM调用 |
|------|------|---------|---------|
| **Intelligence** | 数据收集、可信度评估、结构化 | 确定性规则：计数、去重、评分 | 仅 `extract_node` 调用（提取claim） |
| **Insight Generation** | 分析、总结、推断 | 创意生成 | 专门调用（生成洞察） |

## 3. Intelligence System 改进

### 3.1 新增 `analysis/analyzer.py`

替代当前的简单统计，实现真正的分析逻辑：

```python
class TopicAnalyzer:
    """Intelligence System 的分析模块"""

    def correlate_claims_with_topics(self, topics: List[Dict], claims: List[Dict]) -> Dict[str, List[Dict]]:
        """把 claims 归到对应 topic 下"""

    def aggregate_claims(self, claims: List[Dict]) -> List[Dict]:
        """合并相似 claims，统计出现次数"""

    def calculate_topic_scores(self, topics: List[Dict], claims: List[Dict], docs: List[Dict]) -> List[Dict]:
        """综合计算 topic 信号分（doc_score → claim_score → topic_score）"""

    def detect_trends(self, current: List[Dict], previous: List[Dict]) -> List[Dict]:
        """比较上周数据，判断趋势（emerging/trending_up/trending_down/stable）"""
```

### 3.2 `analyze_node` 升级

```python
def analyze_node(state: AFIState) -> AFIState:
    analyzer = TopicAnalyzer()

    topic_claims = analyzer.correlate_claims_with_topics(
        state["frontier_topics"],
        state["extracted_claims"]
    )

    aggregated_claims = analyzer.aggregate_claims(state["extracted_claims"])

    topic_scores = analyzer.calculate_topic_scores(
        state["frontier_topics"],
        aggregated_claims,
        state["normalized_docs"]
    )

    trends = analyzer.detect_trends(topic_scores, previous_topic_scores)

    return {
        "topic_claims": topic_claims,
        "aggregated_claims": aggregated_claims,
        "topic_scores": topic_scores,
        "trends": trends,
        "status": "analyzed"
    }
```

## 4. Insight Generation System（新增模块）

### 4.1 新增 `insight_generator.py`

```python
class InsightGenerator:
    """用 LLM 生成三类洞察"""

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    def generate_weekly_summary(self, topics: List[Dict], trends: List[Dict],
                               builder_updates: List[Dict], top_claims: List[Dict]) -> str:
        """A类洞察：每周总览（3-5句话）"""

    def generate_topic_briefs(self, topics: List[Dict],
                             topic_claims: Dict[str, List[Dict]]) -> List[Dict]:
        """B类洞察：每个 Topic 一句摘要"""

    def generate_deep_analysis(self, topics: List[Dict], topic_claims: Dict,
                              docs: List[Dict]) -> List[Dict]:
        """C类洞察：Top 3 Topics 深度分析（200-300字结构化段落）"""
```

### 4.2 LLM Prompt 设计

```python
# A类：Weekly Summary Prompt
SUMMARY_PROMPT = """
你是 AI Agent 领域的情报分析师。本周数据：

主题排行：{topics}
趋势变化：{trends}
Builder动态：{builder_updates}
高置信度发现：{top_claims}

请生成3-5句话的每周总览，要求：
1. 指出本周最值得关注的趋势
2. 提到关键选手的关键动作
3. 指出可能的下一个热点

输出格式：纯文本，直接写，不要列表。
"""

# B类：Topic Brief Prompt
BRIEF_PROMPT = """
Topic: {topic_name}
信号分数: {signal_score}
相关发现数: {claims_count}
来源数量: {evidence_count}

生成一句话摘要，说明这个 Topic 本周的动态。简洁、有洞察力。
输出格式：纯文本，一句话。
"""

# C类：Deep Analysis Prompt
DEEP_PROMPT = """
深度分析 Topic: {topic_name}

背景：{topic_description}
相关Claims：{claims_text}
关键证据数：{evidence_count}
趋势：{trend}

请写一段200-300字的深度分析，包含：
- 现状：本周发生了什么
- 驱动因素：为什么这个趋势出现
- 风险/机会：可能的发展方向
- 关键问题：值得关注的不确定因素

输出：结构化段落文本，不要列表。
"""
```

## 5. Pipeline 改造

```
collect → normalize → extract → analyze → generate_insights → output
                                              ↑
                                              │
                                    新增 dedicated LLM 调用
```

### 5.1 新增 `generate_insights_node`

```python
def generate_insights_node(state: AFIState) -> AFIState:
    generator = InsightGenerator(llm_client=LLMClient())

    # A类：每周总览
    summary = generator.generate_weekly_summary(
        state["topic_scores"],
        state["trends"],
        state["builder_updates"],
        state["aggregated_claims"][:10]
    )

    # B类：主题摘要
    briefs = generator.generate_topic_briefs(
        state["topic_scores"],
        state["topic_claims"]
    )

    # C类：深度分析（只对 top 3）
    deep = generator.generate_deep_analysis(
        state["topic_scores"][:3],
        state["topic_claims"],
        state["normalized_docs"]
    )

    return {
        "weekly_summary": summary,
        "topic_briefs": briefs,
        "deep_analysis": deep,
        "status": "insights_generated"
    }
```

### 5.2 `weekly_memo.py` 更新

更新 `WeeklyMemoGenerator.generate()` 接收新参数并格式化输出：

```python
def generate(
    self,
    topics: List[Dict],
    builder_updates: List[Dict],
    insights: List[Dict],  # 保留兼容
    recommended_reading: List[Dict] = None,
    open_questions: List[Dict] = None,
    # 新增
    weekly_summary: str = None,
    topic_briefs: List[Dict] = None,
    deep_analysis: List[Dict] = None,
) -> str:
```

## 6. Weekly Memo 输出结构

```markdown
# Agent Frontier Weekly — 2026-04-02

## 每周总览 (A)
{LLM生成的3-5句话总结}

## 主题动态 (B)
- **agent**: {一句话摘要}
- **langchain**: {一句话摘要}
- **mcp**: {一句话摘要}
...

## 深度分析 (C)
### agent
{200-300字深度分析}

### langchain
{200-300字深度分析}

### mcp
{200-300字深度分析}

## Key Builder Updates
- {entity}: {活动描述}

## 推荐阅读
- {title}: {原因}
```

## 7. 文件变更

| 文件 | 操作 | 说明 |
|------|------|------|
| `analysis/analyzer.py` | 新增 | TopicAnalyzer 类，替代简单统计 |
| `analysis/builder_profiler.py` | 保留 | 小幅优化 |
| `analysis/evolution_tracker.py` | 保留 | 简化为只做趋势检测，洞察生成移到 insight_generator |
| `insight_generator.py` | 新增 | InsightGenerator 类，LLM 洞察生成 |
| `pipeline/nodes.py` | 修改 | 升级 analyze_node，新增 generate_insights_node |
| `pipeline/workflow.py` | 修改 | 添加 generate_insights 节点 |
| `output/weekly_memo.py` | 修改 | 支持新输出格式 |

## 8. 实现顺序

1. **`analysis/analyzer.py`** - Intelligence System 分析逻辑
2. **`insight_generator.py`** - Insight Generation System
3. **`pipeline/nodes.py`** - 节点改造
4. **`pipeline/workflow.py`** - 工作流改造
5. **`output/weekly_memo.py`** - 输出格式更新
6. **测试 & 调试** - 确保 LLM 调用正常

## 9. 注意事项

- 两系统的 LLM 调用分开：extract 用一次，generate_insights 用多次
- C类洞察只对 top 3 topics 生成，避免 LLM 调用过多
- 错误处理：LLM 调用失败时应有 fallback，不阻塞流程
- 置信度评估在 Intelligence System 内完成，Insight Generation 只管生成文本
