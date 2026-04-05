# AFI 开发记录：2026-04-05 ArXiv 战略讨论与实现

## 背景

本次对话发生在 AFI（Agent Frontier Intelligence）项目关于 ArXiv 数据源是否应该继续接入的讨论之后。

---

## 战略决策

### 决策：专注 X，放弃 ArXiv 和 GitHub

**原因**：

1. **ArXiv 关键词搜索 ROI 低** — 采集的论文大量与 AI agent 领域无关（脉冲星观测、量子蒙特卡洛、太阳辐射等），原因是 ArXiv 的关键词匹配机制过于宽泛

2. **ArXiv 论文发现路径是人工筛选** — 用户（徐哲）发现好论文的路径是：综述文章 → 看到陌生词 → 深挖 → 判断工程价值。这个链路依赖"看到不认识词"这个信号，无法自动化

3. **GitHub 长文本处理成本高** — Twitter 内容短，LLM 处理负担可接受；GitHub 是长文本，处理成本高且价值不确定

4. **用户真正依赖的是 Twitter** — 用户关注 Twitter 上的 paper review 博主，通过他们的人工筛选获得高质量论文

### 核心认知更新

> **AFI 的 ArXiv 组件定位错误。ArXiv 不是"发现好论文"的地方，而是"已经发现论文后获取详情"的地方。真正的好论文筛选发生在 Twitter 上，由人工博主完成。**

### 用户的研究流程（参考）

徐哲本人的研究资料收集流程：
1. 高质量论文（近几年精品）
2. 各大模型厂商博客
3. X 上模型负责人的文章
4. 斯坦福等高校课程
5. 经典手搓大模型代码仓库

借助工具自动化：下载 → 转 md → 清洗 → 梳理 → 结构化分类

---

## 实现

### ArXiv 组件（已实现，但标记为低优先级）

**已实现但暂不运行**：
- `collectors/arxiv_collector.py` — ArXiv Atom Feed 采集
- `run.py collect-arxiv` — 独立 ArXiv 采集命令
- `run.py extract-arxiv` — 从 DB 加载 ArXiv docs 并提取 claims
- `config.py` — ARXIV_KEYWORDS（已收窄）

**关键词收窄**：

原来（太宽）：
```
AI agent, autonomous agent, reasoning agent, large language model agent, ...
```

现在（精准）：
```
multi-agent LLM, agentic RAG, LLM agent planning, agentic AI framework,
MCP model context protocol, LLM tool use agent, multi-agent orchestration LLM,
agent memory system, autonomous LLM agent, agent workflow orchestration
```

**验证结果**：
- 采集 100 篇论文，入库
- extract 耗时 188s，提取 50 条 claims
- 发现问题：batch extraction 有 GBK 编码报错（已修）
- 论文质量问题（关键词收窄后有所改善）

### X 采集（核心工作流）

**状态**：已完全恢复

**更新 Cookie**：
- 原因：Twitter auth_token 失效导致爬虫 404
- 解决：从浏览器开发者工具获取新 Cookie
- 验证：10 个关键词全部采集成功，无 404

**采集结果**（2026-04-05）：
```
collect      → 826 条新推文入库，887s
extract      → 505 条新 claims，930s (15.5min)
analyze     → 8 个 frontier topics
weekly       → 完整周报生成，49s
```

---

## 周报内容对比

### 之前（ArXiv 干扰）
- 5 个 topics
- B类 5条
- A类 402字

### 之后（纯 X 数据）
- 8 个 topics（OpenClaw、LangChain、LlamaIndex、crewAI、OpenAI agents、autoGPT、agentic AI、multi-agent）
- B类 8条
- A类 277字

### 内容质量差异

**纯 X 数据周报特点**：
- 实时热点（GitHub Trending、框架新版本发布）
- 开发者动态（KubeCon 展示、Dapr 集成）
- 工程实践（多代理框架对比、生产级部署）

**ArXiv 论文特点**（之前周报）：
- 研究方向（批量上下文强化、事件立体网络）
- 论文方法（训练范式、评估指标）
- 作者名字频繁出现

---

## 技术债务与后续

### P0（阻塞）
- 无

### P1（做完就够用）
- X 采集频率限制：一天只爬一次，避免 Cookie 快速退化
- 实现方式：在 `collect_node` 或 scheduler 层加时间戳检查

### P2（以后再说）
- ArXiv 保留代码但不集成到主流程
- GitHub 暂不考虑
- 可能的改进方向：从 Twitter 帖子中识别 arXiv 链接 → 直接抓对应论文（而非关键词搜索）

---

## 关键文件变更

```
config.py                    — TWITTER_COOKIE 刷新 + ARXIV_KEYWORDS 收窄
collectors/arxiv_collector.py — 新文件（ArXiv 采集器）
storage/doc_store.py         — 新增 get_by_source_type() 方法
run.py                       — 新增 collect-arxiv、extract-arxiv 命令
extraction/claim_extractor.py — GBK 编码修复
```

---

## Git 提交记录（feat/collect-extract-decouple）

| 提交 | 内容 |
|------|------|
| 9ec7f6c | fix: handle non-ASCII chars in LLM response preview on Windows |
| 0de9606 | refactor: narrow ArXiv keywords to reduce irrelevant papers |
| 615211d | feat: add extract-arxiv command for ArXiv claim extraction |
| da9d6ce | feat: add ArXiv collector - research paper intelligence |
| f4c2571 | fix: refresh Twitter Cookie to restore X data collection |

---

## 教训

1. **数据源选择要看用户实际怎么发现内容**，不是看技术上能不能采集
2. **关键词搜索是下策**，人工筛选 + 链接跟踪才是上策
3. **Twitter Cookie 需要定期刷新**，最好有监控或自动告警
4. **ArXiv 论文的价值在工程导向论文**，不在泛关键词搜索
