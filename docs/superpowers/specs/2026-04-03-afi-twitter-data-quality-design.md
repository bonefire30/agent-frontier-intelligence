# AFI Twitter 数据质量升级设计方案

> **Date:** 2026-04-03
> **Project:** Agent Frontier Intelligence (AFI)
> **Scope:** Twitter 采集质量升级 + Claim 抽取质量修复

---

## 1. 问题陈述

### 1.1 Twitter 采集无终止条件
- 当前采集"采到空为止"，没有质量门槛
- 大量低质量推文（噪音、无关内容）进入后续处理

### 1.2 Claim 抽取质量极差
- LLM 抽出的 subject 全是"作者"、"用户"、"文档1"等垃圾
- 没有实体具体性约束，导致所有 downstream 版块报废
- BATCH_SIZE=2 导致 426 篇文档需要 213 次 LLM 调用，耗时 57 分钟

---

## 2. 核心设计原则

1. **Twitter 优先** — GitHub 保持现有逻辑，本次不改动
2. **两阶段解耦** — 采集/过滤 与 抽取/分析 完全分离，各有独立输入输出
3. **复用 existing code** — 直接复用 `information-process/agents/filter_agent.py`
4. **向后兼容** — 旧的 state 文件（CSV路径）仍可被 extract_node 读取

---

## 3. 采集终止条件

### 每个关键词
| 条件 | 值 | 实现状态 |
|------|-----|---------|
| 最多翻页数 | 5 页（每页20条 = 100条raw） | TwitterKeywordSearch 内部控制 |
| 提前终止：3页内过滤后 < 10 条 | 跳过该关键词，标记"信号弱" | **待实现**（v1 只做日志记录） |
| 最少过滤后条数 | 20 条 | 日志参考，不做硬性门控 |

### 全局
| 条件 | 值 |
|------|-----|
| 目标总量 | 至少 200 条 raw tweets |
| 全部关键词轮完后不足 100 条 | 打印警告，但继续管道 |

---

## 4. 过滤流程

### 复用 FilterAgent
- 路径：`information-process/agents/filter_agent.py`
- 导入方式：`sys.path.insert` 添加 `information-process/agents/` 到 Python path
- 配置：
  - `max_days_ago=90`（90天内）
  - `min_engagement=1`
  - `min_followers=100`
  - `min_insight_score=4`

### 过滤输出字段
每条过滤后的推文 JSON 包含：
```json
{
  "内容": "...",
  "时间": "2026-03-15 13:23:09",
  "点赞": 57,
  "评论": 2,
  "转发": 13,
  "简介": "AI researcher",
  "粉丝量": 20554,
  "分类": "前沿消息",
  "筛选原因": "包含优质关键词",
  "is_quality": true,
  "insight_score": 7.5,
  "keyword": "agent"
}
```

---

## 5. 文件结构

```
.afi/
  raw_tweets/           # 原始CSV（保留，用于调试）
  filtered/             # 新增：过滤后JSON，按关键词分离
    2026-04-03/
      agent.json
      langchain.json
      llamaindex.json
      ...
```

### JSON 文件命名
- 格式：`{keyword}.json`
- keyword 中的空格替换为 `_`（如 `autoGPT` → `autoGPT.json`）

---

## 6. collect_node 改动

### 新逻辑
```
for keyword in TWITTER_KEYWORDS:
    raw_tweets = crawl(keyword)          # 复用现有 TwitterKeywordSearch
    filtered = FilterAgent().filter(raw_tweets)  # 过滤
    if len(filtered) >= 20:
        save_json(filtered, keyword)     # 写 filtered/{date}/{keyword}.json
    elif "信号弱":
        continue                        # 跳过
```

### 终止条件判断
- 每页采完后立即调用 FilterAgent，检查过滤后条数
- 3 页内累计过滤后 < 10 条 → 停止翻页，跳过该关键词

### 现有 state 文件兼容
- 同时生成 `.afi/state/collect_{timestamp}.json`，包含 `files: [filtered JSON 路径列表]`
- `extract_node` 从 state 文件读取要处理的 JSON 列表

---

## 7. extract_node 改动

### 输入优先级
1. **优先从 filtered JSON 读取**（本次新增路径）
2. **Fallback 到 CSV**（旧的 state 文件兼容）

### JSON 读取逻辑
```python
filtered_dir = ".afi/filtered/{date}/"
if os.path.exists(filtered_dir):
    files = glob.glob(f"{filtered_dir}/*.json")
    tweets = []
    for f in files:
        tweets.extend(json.load(open(f)))
else:
    # Fallback 到现有 CSV 逻辑
    tweets = load_from_csv(...)
```

### 只处理 is_quality=true 的推文
```python
quality_tweets = [t for t in tweets if t.get("is_quality", False)]
```

---

## 8. Claim 抽取 Prompt 升级

### 改动位置
- 文件：`extraction/claim_extractor.py`
- Prompt 模板增加 `[ENTITY_REQUIRED]` 前缀

### 新 Prompt
```
从以下内容中提取关键声明/观点。主语必须是具体的**人物/团队/项目名**，
不能是"作者"、"用户"、"文档"、"someone"等泛指。

[ENTITY_REQUIRED] 主语约束：
- ✅ 正确：Anthropic、LangChain团队、OpenAI、MCP协议维护者
- ❌ 错误：作者、用户、某人、这个项目、一个公司

内容：
{content}

按以下JSON格式输出（只输出JSON，不要其他内容）:
{{
  "claims": [
    {{
      "subject": "主语（必须是具体的人物/团队/项目名）",
      "predicate": "谓语（做了什么/说了什么）",
      "content": "声明内容摘要",
      "sentiment": "positive|neutral|negative",
      "novelty": "new|evolving|established"
    }}
  ]
}}
```

### 抽取失败时的降级
- 如果 subject 是以下泛指词之一，返回空列表（不算抽取成功）：
  - `["作者", "用户", "文档", "someone", "someone", "this project", "a person", "they"]`
- 不再 fallback 到原始内容作为 subject

---

## 9. BATCH_SIZE 调整

- 从 `BATCH_SIZE=2` 调整为 `BATCH_SIZE=10`
- 预计效果：426 篇文档从 213 次 LLM 调用减少到 ~43 次
- 预计抽取时间：从 57 分钟降到 ~12 分钟

---

## 10. 独立 CLI 测试

### 采集测试
```bash
cd agent-frontier-intelligence
python run.py collect
# 输出：
# [agent] filtered: 45/80, saved to .afi/filtered/2026-04-03/agent.json
# [langchain] filtered: 12/40 (信号弱), skipped
# Total: 45 quality tweets from 1 keyword
```

### 抽取测试（从 filtered JSON）
```bash
python run.py extract --state ".afi/state/collect_20260403T183734.json"
# 输出：
# Loading from filtered JSON (not CSV)
# Processing 45 quality tweets from 1 files
# Extracted 127 claims in 8.2s
```

---

## 11. 不在本次范围内

- GitHub 数据过滤（保持现有逻辑）
- InfluencerDB 独立维护（复用 information-process 的全局实例）
- 周报生成质量（后续单独修复）

---

## 12. 文件清单

### 新增文件
- 无新文件，复用现有文件

### 修改文件
| 文件 | 改动 |
|------|------|
| `pipeline/nodes.py` | `collect_node` 增加 FilterAgent 逻辑 + 终止条件 |
| `pipeline/nodes.py` | `extract_node` 增加从 filtered JSON 读取 + 降级逻辑 |
| `extraction/claim_extractor.py` | Prompt 升级 + 泛指词过滤 |
| `run.py` | 确认各 CLI 入口不变 |

### 复用文件
| 文件 | 用途 |
|------|------|
| `information-process/agents/filter_agent.py` | 过滤逻辑 |
| `information-process/agents/influencer_db.py` | 推主洞见值评分 |
| `information-process/twitter/main.py` | 采集逻辑（已复用） |
