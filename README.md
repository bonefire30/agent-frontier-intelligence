# Agent Frontier Intelligence (AFI)

> AI Agent 领域情报系统 — 自动收集、提取、生成每周前沿动态简报

**技术关键词:** Python · PostgreSQL · LLM · Batch Processing · Data Pipeline

---

## 这是什么

AFI 是一个自动化情报采集 + 生成系统，专注于 AI Agent 这个快速演进的领域。

每周自动抓取 Twitter 和 GitHub 的高信号内容，通过 LLM 提取结构化的声明（claims），生成一份可读的每周简报 — 包含：
- **本周最值得关注的趋势**（具体的主语 + 动作）
- **关键选手的关键动作**（谁发布了什么、收购了什么、推出了什么框架）
- **前沿主题排行**（按信号分排序）

---

## 技术架构

```
collect          →  normalize      →  extract         →  analyze          →  generate_insights  →  output
Twitter/GitHub     去重+Dedup        批量LLM提取        主题检测+关联         三层LLM洞察生成        周报输出
     ↓                                                    ↓
  Decoupled CLI (独立运行)                     BuilderProfiler (实体追踪)
  raw_tweets/ (本地文件)                      PostgreSQL (持久化)
```

### 六个阶段

| 阶段 | 做什么 | 关键技术 |
|------|--------|---------|
| `collect` | 爬取 Twitter + GitHub | TwitterCookie 认证，GitHub REST API |
| `normalize` | 去重 | 相似度 dedup |
| `extract` | **批量 LLM 提取 claims** | DeepSeek LLM，每批 10 条，自动重试 + backoff |
| `analyze` | 主题检测 + 实体追踪 | FrontierTopicDetector + BuilderProfiler |
| `generate_insights` | **三层洞察生成** | A类(总览) / B类(主题摘要) / C类(深度分析) |
| `output` | 输出周报 markdown | 持久化到 PostgreSQL |

### 亮点设计

- **Decoupled CLI** — `collect` 和 `extract` 解耦，单独运行：
  ```
  python run.py collect           # 爬取，耗时 ~10min
  python run.py extract --state .afi/state/collect_xxx.json   # LLM提取，不用重爬
  python run.py analyze          # 分析 + 生成周报
  ```
- **批量 LLM 处理** — 从 N×1 顺序调用改为每批 10 条，将 426 条推文的提取时间从 ~57min 降到 ~10min
- **质量过滤** — FilterAgent 对推文进行质量分类，只处理 `is_quality=true` 的内容
- **LLM 重试机制** — 429/500 错误自动指数退避重试 3 次
- **Schema 设计与调试** — 自己排查并修复了 migration 和 store 实现之间的 schema 不匹配（claims 表缺 doc_id、doc_store 写错表名）

---

## 快速开始

### 前置依赖

```bash
# Python 3.10+
conda create -n afi python=3.11 && conda activate afi
pip install psycopg2-binary pandas openai

# PostgreSQL（本地或远程）
# 创建数据库：afi_intelligence
createdb afi_intelligence
```

### 环境变量

```bash
export TWITTER_COOKIE="your_twitter_cookie_here"
export DEEPSEEK_API_KEY="your_deepseek_key_here"
export AFI_DB_PASSWORD="your_db_password"   # 默认：123456
```

### 运行

```bash
# 完整流程（首次运行）
python run.py weekly

# 分阶段运行（修改代码后不需要重新爬取）
python run.py collect
python run.py extract --state ".afi/state/collect_20260404T120000.json"
python run.py analyze
```

### 输出示例

生成的周报在 PostgreSQL 中持久化，可通过 CLI 查询：

```bash
python run.py query --week 2026-W14
python run.py query --topic "Claude MCP"
python run.py query --person "Anthropic"
```

### Research Agent（对话式检索）

在已有 Twitter 情报入库的前提下，用 **ReAct + Function Calling** 回答自然语言问题（工具检索 claims / 原始推文 / 主题趋势 / 周报）：

```bash
python run.py agent "MCP 协议最近有什么动态？"
python run.py agent -i   # 交互模式
```

### Web UI（SSE 流式 ReAct 过程）

启动 FastAPI，浏览器中实时展示每一步「思考 → 工具调用 → 观察」与最终回答：

```bash
pip install fastapi "uvicorn[standard]"
python run.py serve
# 打开 http://127.0.0.1:8000/  （API 文档: /docs）
```

---

## 项目结构

```
agent-frontier-intelligence/
├── collectors/          # GitHub 数据采集
├── normalization/        # 数据去重
├── extraction/           # LLM Claims 提取（ClaimExtractor）
├── analysis/             # 主题检测 / 实体追踪 / 趋势分析
│   ├── frontier_detector.py   # 主题信号检测
│   ├── builder_profiler.py     # 实体活动追踪
│   └── evolution_tracker.py    # 趋势 + 推荐阅读
├── insight_generator.py  # 三层洞察生成（A/B/C类）
├── output/              # 周报输出
├── pipeline/            # Pipeline 节点定义
├── storage/             # PostgreSQL 持久化
│   ├── claim_store.py       # Claims 存储
│   ├── doc_store.py         # 原始文档存储
│   └── topic_store.py        # 主题状态存储
├── utils/
│   └── llm_client.py        # 共享 LLM 客户端（重试 + backoff + tool 调用）
├── agent/
│   ├── research_agent.py    # Research Agent（ReAct 循环）
│   ├── streaming_agent.py   # SSE 流式事件（供 Web UI）
│   └── tools.py             # 工具定义与执行（检索 DB）
├── api/
│   └── server.py            # FastAPI：/api/agent/stream、周报/主题 JSON、首页
├── web/
│   └── index.html           # 单页前端（零构建）
├── requirements.txt         # Python 依赖
└── run.py                # CLI 入口（含 serve）
```

---

## 数据模型

```
intelligence_documents     # 爬取回来的原始文档
    └── claims              # LLM 提取的声明（关联到 doc_id）
          └── claim_evidence  # Claim ↔ Doc 的多对多关系
    └── entities            # 检测到的实体（公司/人/框架）
    └── topics              # 主题（带信号分）
    └── memos               # 生成的周报
```

---

## 测试

```bash
pytest tests/ -v
```

当前测试覆盖：
- `test_claim_extractor.py` — 批量提取 + 部分失败降级
- `test_llm_client.py` — 429/500 错误重试 + backoff
- `test_builder_profiler.py` — GitHub release → builder update
- `test_weekly_memo.py` — fallback 文本生成

---

## 简历可讲的部分

1. **用 AI 加速开发** — 全程用 LLM 辅助开发，独立完成完整的数据 pipeline
2. **批量 LLM 处理** — 发现 N×1 顺序调用太慢，重构为批量处理，将耗时从 ~57min 降到 ~10min
3. **Decoupled CLI 架构** — 将耦合的 collect+extract 解耦，支持独立运行，避免每次改代码都要重爬数据
4. **DB Schema 调试** — 自己排查 PostgreSQL migration 和 ORM store 之间的 schema 不匹配
5. **三层洞察生成** — 用 LLM 做结构化的情报分析（A类总览 / B类摘要 / C类深度分析）
