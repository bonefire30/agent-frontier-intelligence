# AFI Weekly Memo 修复计划

## 背景

`run.py weekly` 跑了 1.5 小时、358 次 GitHub API 调用，但输出的周报几乎为空：
- `weekly_summary`: 空
- `builder_updates`: 空
- `insights`: 空
- `open_questions`: 空

## 根因

1. **LLM 提取是 N×1 顺序调用** — `extract_node` 对每个 doc 调一次 LLM，失败则静默 skip
2. **BuilderProfiler 数据不匹配** — GitHub issues 内容不匹配活动关键词（released/announced 等）
3. **open_questions 依赖 claims 对立组合** — claims 提取失败导致无法生成

---

## 已确认的修复决策

| # | 决策 | 文件 | CC 时间 |
|---|------|------|---------|
| 1A | 批量 LLM 提取（每批 10-20 docs） | `extraction/claim_extractor.py`, `pipeline/nodes.py` | ~15min |
| 2A | Releases 作为 builder_updates 优先数据源 | `collectors/github_collector.py`, `analysis/builder_profiler.py`, `pipeline/nodes.py` | ~10min |
| 3A | WeeklyMemoGenerator fallback 说明 | `output/weekly_memo.py` | ~5min |
| 4A | LLM API 3次重试 + exponential backoff | `utils/llm_client.py` (new) | ~5min |
| 5A | 提取共享 LLMClient 到 `utils/llm_client.py` | `utils/llm_client.py` (new), `insight_generator.py`, `extraction/claim_extractor.py` | ~5min |
| 6A | GitHub Collector 子资源失败降级处理 | `collectors/github_collector.py` | ~5min |
| 7A | 为每个修复写测试 | `tests/` | ~15min |

**Total: ~60min CC, 7 files changed, 1 new file**

---

## 不在本次范围内

- Twitter collector 重构
- Database persistence（claims 缓存、增量更新）
- Async/并发改造
- Weekly memo 格式改版

---

## 修复后数据流

```
collect_node → normalize_node → extract_node → analyze_node → generate_insights_node → output_node
                  (358 docs)    (批量LLM ~25次+重试)           (claims充足)
                  + releases 单独路径给 builder_updates
```

---

## 测试覆盖（9 个 GAP）

| 测试文件 | 测试场景 |
|---------|---------|
| `test_claim_extractor.py` | `extract_batch()` partial failure |
| `test_claim_extractor.py` | `extract_batch()` all fail (returns []) |
| `test_llm_client.py` | 429 retry 3x with backoff |
| `test_llm_client.py` | 500 retry → eventually succeeds |
| `test_llm_client.py` | 429 exhausted retries → raises |
| `test_github_collector.py` | releases 404 → skip, continue issues/commits |
| `test_github_collector.py` | all 3 sub-resources fail → returns [] |
| `test_github_collector.py` | malformed release dict → returns None |
| `test_weekly_memo.py` | weekly_summary=None → shows fallback text |
| `test_weekly_memo.py` | recommended_reading=[] → shows placeholder |
| `test_builder_profiler.py` | release doc with company → generates update |
| `test_builder_profiler.py` | issue doc (no activity keywords) → no false positive |

---

## 实施顺序

1. **Lane A:** `utils/llm_client.py` (shared LLMClient + retry + backoff)
2. **Lane B (并行):** ClaimExtractor 批量重构 + WeeklyMemoGenerator fallback + Collector 降级
3. **Lane C (并行):** BuilderProfiler + releases 数据源
4. **Lane D:** 写所有测试

---

## 关键文件路径

```
agent-frontier-intelligence/
├── utils/
│   └── llm_client.py          [NEW] shared LLM client with retry
├── extraction/
│   └── claim_extractor.py     [修改] 批量提取
├── collectors/
│   └── github_collector.py    [修改] 降级处理
├── analysis/
│   └── builder_profiler.py    [修改] 支持 releases
├── output/
│   └── weekly_memo.py         [修改] fallback 说明
├── insight_generator.py        [修改] 使用共享 LLMClient
├── pipeline/
│   └── nodes.py               [修改] 适配批量提取
└── tests/
    ├── test_claim_extractor.py
    ├── test_llm_client.py
    ├── test_github_collector.py
    ├── test_builder_profiler.py
    └── test_weekly_memo.py
```
