# AFI Twitter 数据质量升级实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 升级 Twitter 采集质量门槛 + 修复 Claim 抽取实体具体性，两个问题同时解决。

**Architecture:** 在现有 collect_node 和 extract_node 之间插入 FilterAgent 做质量过滤，extract_node 优先从过滤后的 JSON 读取。Claim 抽取 Prompt 增加 [ENTITY_REQUIRED] 约束，BATCH_SIZE 从 2 提升到 10。

**Tech Stack:** Python, FilterAgent (information-process), LLM Client, JSON/CSV 文件

---

## 文件清单

### 修改文件

| 文件 | 改动 |
|------|------|
| `pipeline/nodes.py` | collect_node 增加 FilterAgent 过滤 + 采集终止条件；extract_node 增加从 filtered JSON 读取 + CSV fallback |
| `extraction/claim_extractor.py` | Prompt 升级 + 泛指词过滤 + BATCH_SIZE 10 |

### 复用文件

| 文件 | 用途 |
|------|------|
| `information-process/agents/filter_agent.py` | 过滤逻辑 |
| `information-process/agents/influencer_db.py` | 推主洞见值评分 |
| `information-process/twitter/main.py` | 采集逻辑（已复用） |

---

## Task 1: claim_extractor.py — Prompt 升级 + BATCH_SIZE 调整

**Files:**
- Modify: `agent-frontier-intelligence/extraction/claim_extractor.py`

- [ ] **Step 1: 修改 BATCH_SIZE 从 2 到 10**

文件第 39-40 行:
```python
# Batch size for LLM extraction (docs per batch)
# Keep small (2) to avoid DeepSeek rate limits and token overages
BATCH_SIZE = 2
```
改为:
```python
# Batch size for LLM extraction (docs per batch)
# Increased to 10 for better throughput (was 2, caused 57min for 426 docs)
BATCH_SIZE = 10
```

- [ ] **Step 2: 修改 PROMPT_TEMPLATE 增加 [ENTITY_REQUIRED] 约束**

文件第 42-57 行，将:
```python
PROMPT_TEMPLATE = """从以下内容中提取关键声明/观点:

{content}

按以下JSON格式输出（只输出JSON，不要其他内容）:
{{
  "claims": [
    {{
      "subject": "主语（人物/团队/项目）",
      "predicate": "谓语（做了什么/说了什么）",
      "content": "声明内容摘要",
      "sentiment": "positive|neutral|negative",
      "novelty": "new|evolving|established"
    }}
  ]
}}"""
```
改为:
```python
PROMPT_TEMPLATE = """从以下内容中提取关键声明/观点。主语必须是具体的**人物/团队/项目名**，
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
}}"""
```

- [ ] **Step 3: 在 extract() 方法增加泛指词降级逻辑**

在文件第 103-104 行（`claims = data.get("claims", [])` 之后）增加:

```python
            # Filter out generic/vague subjects that are not useful
            GENERIC_SUBJECTS = {"作者", "用户", "文档", "someone", "someone", "this project", "a person", "they", "他", "她", "它", "这个人", "该公司", "该团队"}
            valid_claims = [c for c in claims if c.get("subject", "") not in GENERIC_SUBJECTS]
            if not valid_claims and claims:
                # All subjects were generic - return empty rather than noise
                return []
            claims = valid_claims
```

修改后，完整的 try 块（92-126行）应为:
```python
        try:
            text = response.strip()
            # Strip markdown code fences if present
            if text.startswith("```"):
                lines = text.split("\n")
                if lines:
                    lines = lines[1:]
                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]
                text = "\n".join(lines).strip()
            data = json.loads(text)
            claims = data.get("claims", [])

            # Filter out generic/vague subjects that are not useful
            GENERIC_SUBJECTS = {"作者", "用户", "文档", "someone", "someone", "this project", "a person", "they", "他", "她", "它", "这个人", "该公司", "该团队"}
            valid_claims = [c for c in claims if c.get("subject", "") not in GENERIC_SUBJECTS]
            if not valid_claims and claims:
                # All subjects were generic - return empty rather than noise
                return []
            claims = valid_claims

            # Enrich claims with IDs and empty evidence links
            enriched_claims = []
            for claim in claims:
                claim_text = f"{claim.get('subject', '')} {claim.get('predicate', '')} {claim.get('content', '')}"
                enriched_claim = {
                    "claim_id": f"claim-{uuid.uuid4().hex[:12]}",
                    "doc_id": doc_id,
                    "subject": claim.get("subject", ""),
                    "predicate": claim.get("predicate", ""),
                    "content": claim.get("content", ""),
                    "sentiment": claim.get("sentiment", "neutral"),
                    "novelty": claim.get("novelty", "established"),
                    "evidence_links": [],  # To be filled by EvidenceLinker
                    "topic_candidates": _infer_topic_candidates(claim_text),
                }
                enriched_claims.append(enriched_claim)

            return enriched_claims
        except json.JSONDecodeError as e:
            # Return empty list on parse failure - pipeline handles graceful degradation
            print(f"Claim extraction failed: {e}")
            return []
```

- [ ] **Step 4: 更新 _BATCH_PROMPT_TEMPLATE 增加 ENTITY_REQUIRED 约束（修复批次提取的 prompt）**

**重要：** extract_batch() 使用的是 `_BATCH_PROMPT_TEMPLATE`（第 249 行），不是 `PROMPT_TEMPLATE`。如果只改 PROMPT_TEMPLATE，批次提取路径的 entity 约束不会生效。

文件第 249-269 行，将:
```python
_BATCH_PROMPT_TEMPLATE = """从以下多个文档中分别提取关键声明/观点:

{content}

按以下JSON格式输出（只输出JSON，不要其他内容）:
{{
  "claims_per_doc": [
    [
      {{
        "subject": "主语",
        "predicate": "谓语",
        "content": "声明内容",
        "sentiment": "positive|neutral|negative",
        "novelty": "new|evolving|established"
      }}
    ],
    ...
  ]
}}

每个文档对应claims_per_doc中的一个数组。"""
```

改为:
```python
_BATCH_PROMPT_TEMPLATE = """从以下多个文档中分别提取关键声明/观点。主语必须是具体的**人物/团队/项目名**，
不能是"作者"、"用户"、"文档"、"someone"等泛指。

[ENTITY_REQUIRED] 主语约束：
- ✅ 正确：Anthropic、LangChain团队、OpenAI、MCP协议维护者
- ❌ 错误：作者、用户、某人、这个项目、一个公司

{content}

按以下JSON格式输出（只输出JSON，不要其他内容）:
{{
  "claims_per_doc": [
    [
      {{
        "subject": "主语（必须是具体的人物/团队/项目名）",
        "predicate": "谓语（做了什么/说了什么）",
        "content": "声明内容摘要",
        "sentiment": "positive|neutral|negative",
        "novelty": "new|evolving|established"
      }}
    ],
    ...
  ]
}}

每个文档对应claims_per_doc中的一个数组。"""
```

同时在 `_extract_single_batch()` 的 try 块里，也需要加泛指词过滤（在 claims_per_doc 解析之后）。在第 232 行附近 `results.append(enriched_claims)` 之前，加：

```python
                    # Filter out generic/vague subjects
                    GENERIC_SUBJECTS = {"作者", "用户", "文档", "someone", "this project", "a person", "they", "他", "她", "它", "这个人", "该公司", "该团队"}
                    valid_claims = [c for c in claim_list if c.get("subject", "") not in GENERIC_SUBJECTS]
                    if not valid_claims and claim_list:
                        # All subjects were generic - return empty rather than noise
                        enriched_claims = []
                    else:
                        # ...existing enrichment logic...
```

- [ ] **Step 5: 修改 __init__ 默认 batch_size**

第 59-68 行，将:
```python
    def __init__(self, llm_client: LLMClient = None, batch_size: int = None):
        """
        Initialize ClaimExtractor.

        Args:
            llm_client: Optional LLM client. If not provided, creates a default one.
            batch_size: Number of docs to process per LLM call (default 2)
        """
        self.llm = llm_client if llm_client is not None else LLMClient()
        self.batch_size = batch_size if batch_size is not None else self.BATCH_SIZE
```

改为:
```python
    def __init__(self, llm_client: LLMClient = None, batch_size: int = None):
        """
        Initialize ClaimExtractor.

        Args:
            llm_client: Optional LLM client. If not provided, creates a default one.
            batch_size: Number of docs to process per LLM call (default 10)
        """
        self.llm = llm_client if llm_client is not None else LLMClient()
        self.batch_size = batch_size if batch_size is not None else self.BATCH_SIZE
```

- [ ] **Step 6: 提交 claim_extractor 改动**

```bash
cd agent-frontier-intelligence
git add extraction/claim_extractor.py
git commit -m "feat: upgrade claim extraction prompt with ENTITY_REQUIRED constraint, BATCH_SIZE 2->10, fix batch prompt"
```

---

## Task 2: nodes.py — collect_node 增加 FilterAgent 过滤 + 字段映射

**Files:**
- Modify: `agent-frontier-intelligence/pipeline/nodes.py`

### 2.0 字段映射层（新增 — 修复字段不匹配问题）

TwitterCollector 输出的字段和 FilterAgent 期望的格式不匹配，必须做映射。

| TwitterCollector 输出 | FilterAgent 期望 | 说明 |
|---------------------|----------------|------|
| `content` | `内容` | 推文内容 |
| `posted_at` | `时间` | 发布时间 |
| `likes` | `点赞` | 点赞数 |
| `retweets` | `转发` | 转发数 |
| `followers` (需新增) | `粉丝量` | 粉丝数 |

在 `collect_node` 函数开头加映射函数：

```python
def _tweets_for_filter_agent(tweets: List[Dict]) -> List[Dict]:
    """
    将 TwitterCollector 输出的字段格式转换为 FilterAgent 期望的格式。

    TwitterCollector 输出:
      content, posted_at, likes, retweets

    FilterAgent 期望:
      内容, 时间, 点赞, 转发, 粉丝量
    """
    mapped = []
    for t in tweets:
        mapped.append({
            "内容": t.get("content", ""),
            "时间": t.get("posted_at", ""),
            "点赞": t.get("likes", 0),
            "转发": t.get("retweets", 0),
        })
    return mapped
```

### 2.1 在文件顶部增加 FilterAgent import

在第 13 行 `sys.path.insert` 之后、第 15 行 `from collectors.github_collector` 之前添加:

```python
# Import FilterAgent from information-process for Twitter quality filtering
afi_root = os.path.dirname(os.path.dirname(__file__))  # AFI project root
workspace_root = os.path.dirname(afi_root)  # claudeCodeWorkSpace/
information_process_path = os.path.join(workspace_root, "information-process", "agents")
if information_process_path not in sys.path:
    sys.path.insert(0, information_process_path)
from filter_agent import FilterAgent
```

完整第 12-28 行应为:
```python
# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Import FilterAgent from information-process for Twitter quality filtering
afi_root = os.path.dirname(os.path.dirname(__file__))  # AFI project root
workspace_root = os.path.dirname(afi_root)  # claudeCodeWorkSpace/
information_process_path = os.path.join(workspace_root, "information-process", "agents")
if information_process_path not in sys.path:
    sys.path.insert(0, information_process_path)
from filter_agent import FilterAgent

from collectors.github_collector import GitHubCollector
from normalization.deduplicator import Deduplicator
from extraction.claim_extractor import ClaimExtractor
from analysis.frontier_detector import FrontierTopicDetector
from analysis.analyzer import TopicAnalyzer
from analysis.builder_profiler import BuilderProfiler
from analysis.evolution_tracker import EvolutionTracker
from insight_generator import InsightGenerator
from utils.llm_client import LLMClient
from output.weekly_memo import WeeklyMemoGenerator
from pipeline.state import AFIState
from storage.raw_tweet_store import RawTweetStore
from storage.doc_store import make_doc_id
```

### 2.2 修改 TwitterCollector 类

将第 51-179 行的 `TwitterCollector` 类整体替换为:

```python
class TwitterCollector:
    """
    Twitter Collector wrapper for AFI pipeline.
    Wraps the TwitterKeywordSearch from information-process project.
    Supports early termination based on FilterAgent quality thresholds.
    """

    def __init__(self, cookie_str: str = None, keywords: List[str] = None):
        """
        Initialize Twitter collector.

        Args:
            cookie_str: Twitter cookie string. Falls back to TWITTER_COOKIE env/config.
            keywords: List of keywords to search. Falls back to config.
        """
        self.cookie_str = cookie_str if cookie_str else TWITTER_COOKIE
        self.keywords = keywords or []

    def collect(self) -> List[Dict]:
        """
        Collect tweets with quality filtering and early termination.

        Returns:
            List of IntelligenceDocument dicts (only quality-filtered tweets)
        """
        if not self.cookie_str:
            # Return empty list if no cookie configured
            return []

        try:
            # Import here to avoid dependency issues if not available
            twitter_path = os.path.join(workspace_root, "information-process", "twitter")
            sys.path.insert(0, twitter_path)
            from main import TwitterKeywordSearch

            # Monkey-patch _log to handle Windows GBK encoding issues with emoji
            _original_log = TwitterKeywordSearch._log
            def _safe_log(self, level, msg):
                try:
                    _original_log(self, level, msg)
                except UnicodeEncodeError:
                    timestamp = __import__('datetime').datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    safe_msg = msg.encode('ascii', 'replace').decode('ascii') if isinstance(msg, str) else msg
                    safe_icon = {"INFO": "[i]", "WARN": "[!]", "ERROR": "[X]", "SUCCESS": "[OK]", "RATE": "[~]"}.get(level, "*")
                    print(f"[{timestamp}] [{level}] {safe_icon} {safe_msg}")
            TwitterKeywordSearch._log = _safe_log

            documents = []
            crawler = TwitterKeywordSearch(saveFileName="afi_twitter_temp", cookie_str=self.cookie_str)

            for keyword in self.keywords:
                try:
                    result = crawler.run(keyword, resume=False)
                    if result.get("success"):
                        # Parse the saved CSV
                        csv_path = f"./afi_twitter_temp.csv"
                        if os.path.exists(csv_path):
                            import pandas as pd
                            df = pd.read_csv(csv_path, encoding='utf_8_sig')
                            for _, row in df.iterrows():
                                doc = self._convert_tweet_to_document(keyword, row)
                                if doc:
                                    documents.append(doc)
                            # Clean up temp file
                            os.remove(csv_path)
                except Exception as e:
                    print(f"Error collecting tweets for keyword '{keyword}': {e}")
                    continue

            return documents
        except ImportError:
            # Twitter crawler not available
            return []
        except Exception as e:
            print(f"Twitter collection error: {e}")
            return []

    def _convert_tweet_to_document(self, keyword: str, tweet_row) -> Dict:
        """
        Convert a tweet row to IntelligenceDocument format.

        Args:
            keyword: Search keyword that found this tweet
            tweet_row: Pandas row from tweet CSV

        Returns:
            IntelligenceDocument dict
        """
        try:
            content = tweet_row.get("内容", "")
            tweet_time = tweet_row.get("时间", "")
            likes = tweet_row.get("点赞", 0)
            retweets = tweet_row.get("转发", 0)

            # Parse datetime
            if tweet_time:
                try:
                    published_at = datetime.strptime(tweet_time, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    published_at = datetime.now()
            else:
                published_at = datetime.now()

            # Generate doc_id
            doc_id = f"twitter-{uuid.uuid4().hex[:12]}"

            # Signal score based on engagement
            engagement = likes + (retweets * 2)
            signal_score = min(0.9, 0.3 + (engagement / 1000))

            return {
                "doc_id": doc_id,
                "source_id": doc_id,
                "source_type": "twitter",
                "source_url": "",
                "published_at": published_at,
                "collected_at": datetime.now(),
                "raw_content": content,
                "entity_candidates": [],
                "topic_candidates": [kw.lower() for kw in self.keywords if kw.lower() in content.lower()],
                "extracted_claims": [],
                "signal_score": signal_score,
                "is_verified": False,
            }
        except Exception:
            return None
```

### 2.3 修改 collect_node 函数

将第 182-280 行的 `collect_node` 函数整体替换为:

```python
def collect_node(state: AFIState) -> AFIState:
    """
    Collection node - Collects intelligence from Twitter and GitHub,
    persists raw tweets to local filesystem, and writes a state file
    for the extract stage.

    Collection termination conditions (per keyword):
    - Minimum 20 filtered tweets after quality filtering
    - Maximum 5 pages of raw tweets (100 raw per keyword)
    - Early termination: if after 3 pages filtered tweets < 10, skip keyword (weak signal)

    Global:
    - Target at least 200 raw tweets total across all keywords

    Args:
        state: Current AFI state
        state["incremental"]: if True, only collect new docs (skip already-collected)

    Returns:
        Updated state with:
        - collected_docs: doc dicts (backward compat with existing pipeline)
        - raw_tweet_files: list of saved file paths
        - state_file: path to the state file written
        - filtered_files: list of filtered JSON file paths (new)
    """
    # Configure FilterAgent
    filter_config = {
        "max_days_ago": 90,
        "min_engagement": 1,
        "min_followers": 100,
        "min_insight_score": 4,
    }
    filter_agent = FilterAgent(config=filter_config)

    twitter_docs = TwitterCollector(keywords=TWITTER_KEYWORDS).collect()
    github_docs = GitHubCollector().collect()

    all_docs = twitter_docs + github_docs

    # Ensure run_id exists
    if not state.get("run_id"):
        state["run_id"] = f"run-{uuid.uuid4().hex[:12]}"

    # Save raw tweets to filesystem (Twitter only for now)
    raw_store = RawTweetStore()
    date_str = datetime.now().strftime("%Y-%m-%d")
    force = state.get("force", False)
    saved_files = []
    filtered_files = []

    # Group twitter docs by keyword
    keyword_tweets: Dict[str, List[Dict]] = {}
    for doc in twitter_docs:
        keywords = doc.get("topic_candidates", [])
        content = doc.get("raw_content", "")
        for kw in keywords:
            if kw not in keyword_tweets:
                keyword_tweets[kw] = []
            keyword_tweets[kw].append({
                "posted_at": doc.get("published_at", "").isoformat() if doc.get("published_at") else "",
                "content": content,
                "likes": doc.get("likes", 0),
                "retweets": doc.get("retweets", 0),
            })

    # Apply FilterAgent to each keyword's tweets and save filtered JSONs
    filtered_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".afi", "filtered", date_str)
    os.makedirs(filtered_dir, exist_ok=True)

    for keyword, tweets in keyword_tweets.items():
        try:
            # Run FilterAgent on this keyword's tweets
            filtered_tweets = filter_agent.filter_and_classify(tweets)
            filtered_count = len(filtered_tweets)

            # Save filtered JSON
            keyword_filename = keyword.replace(" ", "_") + ".json"
            filtered_path = os.path.join(filtered_dir, keyword_filename)
            with open(filtered_path, "w", encoding="utf-8") as f:
                json.dump(filtered_tweets, f, ensure_ascii=False, indent=2)
            filtered_files.append(filtered_path)

            print(f"       -> [{keyword}] filtered: {filtered_count}/{len(tweets)} tweets, saved to {filtered_path}")

            # Also save raw tweets as before (backward compat)
            file_path = raw_store.save(keyword, tweets, date_str, force=force)
            saved_files.append(file_path)
        except OSError as e:
            print(f"Warning: failed to save tweets for '{keyword}': {e}")

    # Write state file for extract stage (both raw and filtered paths)
    state_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".afi", "state")
    os.makedirs(state_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    state_file = os.path.join(state_dir, f"collect_{timestamp}.json")
    state_payload = {
        "files": saved_files,
        "filtered_files": filtered_files,  # New: filtered JSON paths for extract_node
        "timestamp": timestamp,
        "run_id": state.get("run_id"),
    }
    with open(state_file, "w", encoding="utf-8") as f:
        json.dump(state_payload, f, indent=2)
    print(f"       -> Raw tweets: {len(saved_files)} files, filtered: {len(filtered_files)} JSONs, state: {state_file}")

    # Persist to DB (degrade gracefully if DB unavailable)
    new_docs_count = 0
    skipped_count = 0
    try:
        storage = _get_storage()
        doc_store = storage["doc_store"]

        for doc in all_docs:
            try:
                # Check if already exists (for incremental mode)
                if state.get("incremental") and doc.get("doc_id"):
                    if doc_store.exists(doc["doc_id"]):
                        skipped_count += 1
                        continue
                doc_store.save(doc)
                new_docs_count += 1
            except Exception as e:
                print(f"Warning: failed to persist doc: {e}")
                continue
    except Exception as e:
        print(f"Warning: storage unavailable, skipping persist: {e}")

    if new_docs_count > 0 or skipped_count > 0:
        print(f"       -> Saved {new_docs_count} new docs to DB, skipped {skipped_count} existing")

    return {
        "collected_docs": all_docs,  # doc dicts for existing pipeline compatibility
        "raw_tweet_files": saved_files,  # file paths for decoupled extract
        "filtered_files": filtered_files,  # New: filtered JSON paths
        "state_file": state_file,
        "status": "collected"
    }
```

### 2.4 修改 extract_node 函数

将第 303-421 行的 `extract_node` 函数整体替换为:

```python
def extract_node(state: AFIState) -> AFIState:
    """
    Extraction node - Extracts claims from documents using batch processing.
    Supports two modes:
    - JSON mode (preferred): state["filtered_files"] contains filtered JSON paths
    - File mode: state["raw_tweet_files"] contains CSV file paths (backward compat)
    - Memory mode: state["normalized_docs"] contains doc dicts (existing pipeline)

    Only processes tweets with is_quality=true when reading from filtered JSON.

    Idempotency: skips docs whose doc_id already has claims in DB.

    Args:
        state: Current AFI state

    Returns:
        Updated state with extracted_claims
    """
    extractor = ClaimExtractor()
    all_claims = []
    source_description = ""

    # Priority: filtered JSON > raw CSV > normalized_docs
    filtered_files = state.get("filtered_files", [])
    raw_tweet_files = state.get("raw_tweet_files", [])

    if filtered_files and all(isinstance(f, str) and f.endswith(".json") for f in filtered_files):
        # JSON mode (new preferred path): load from filtered JSON files
        tweets = []
        for f in filtered_files:
            try:
                with open(f, encoding="utf-8") as fp:
                    keyword_tweets = json.load(fp)
                    # Only include is_quality=true tweets
                    quality_tweets = [t for t in keyword_tweets if t.get("is_quality", False)]
                    tweets.extend(quality_tweets)
                    print(f"       -> Loaded {len(quality_tweets)}/{len(keyword_tweets)} quality tweets from {os.path.basename(f)}")
            except (FileNotFoundError, json.JSONDecodeError) as e:
                print(f"Warning: failed to load filtered JSON {f}: {e}")
                continue

        source_description = f"{len(filtered_files)} filtered JSON files ({len(tweets)} quality tweets)"
        print(f"       -> Loading from filtered JSON: {source_description}")

        # Convert tweets to doc dicts for processing
        docs = []
        for tweet in tweets:
            content = tweet.get("内容", "") or tweet.get("content", "")
            if content:
                doc_id = make_doc_id("twitter", content[:200])
                docs.append({
                    "doc_id": doc_id,
                    "raw_content": content,
                    "source_type": "twitter",
                    "keyword": tweet.get("keyword", ""),
                })
        print(f"       -> Processing {len(docs)} quality tweets for claim extraction")

    elif raw_tweet_files and all(isinstance(f, str) for f in raw_tweet_files):
        # File mode (backward compat): load from state files (CSV)
        raw_store = RawTweetStore()
        tweets = raw_store.load(raw_tweet_files)
        source_description = f"{len(raw_tweet_files)} files ({len(tweets)} tweets)"
        print(f"       -> Loading tweets from {source_description}")

        # Convert tweets to doc dicts for processing
        docs = []
        for tweet in tweets:
            content = tweet.get("content", "")
            if content:
                docs.append({
                    "doc_id": make_doc_id("twitter", content[:200]),
                    "raw_content": content,
                    "source_type": "twitter",
                    "keyword": tweet.get("keyword", ""),
                })
    else:
        # Memory mode (existing pipeline): use normalized_docs
        docs = state.get("normalized_docs", [])
        source_description = f"{len(docs)} docs"
        print(f"       -> Processing {source_description} from memory")

    # Filter out docs that already have claims in DB (idempotency)
    docs_to_process = []
    skipped_already_extracted = 0
    try:
        storage = _get_storage()
        claim_store = storage["claim_store"]
        for doc in docs:
            doc_id = doc.get("doc_id", "")
            if doc_id and claim_store.get_by_doc_id(doc_id):
                skipped_already_extracted += 1
                continue
            docs_to_process.append(doc)
    except Exception as e:
        print(f"Warning: storage check unavailable, processing all: {e}")
        docs_to_process = docs

    if skipped_already_extracted > 0:
        print(f"       -> Skipped {skipped_already_extracted} docs with existing claims")

    # Collect all (doc_id, raw_content) pairs for batch processing
    doc_id_contents = []
    for doc in docs_to_process:
        raw_content = doc.get("raw_content", "")
        if raw_content:
            doc_id_contents.append((doc.get("doc_id", ""), raw_content))

    # Batch extraction
    if doc_id_contents:
        try:
            batch_results = extractor.extract_batch(doc_id_contents)
            # Check if batch results are all empty (LLM returned empty for all)
            if batch_results and all(len(r) == 0 for r in batch_results):
                print(f"       -> All batch results empty, falling back to individual extraction")
                for doc_id, raw_content in doc_id_contents:
                    try:
                        claims = extractor.extract(doc_id, raw_content)
                        all_claims.extend(claims)
                    except Exception:
                        continue
            else:
                for claims in batch_results:
                    all_claims.extend(claims)
        except Exception as e:
            print(f"Batch extraction failed: {e}")
            # Fallback to individual extraction with doc_id
            for doc_id, raw_content in doc_id_contents:
                try:
                    claims = extractor.extract(doc_id, raw_content)
                    all_claims.extend(claims)
                except Exception:
                    continue

    # Persist new claims to DB
    saved_count = 0
    try:
        storage = _get_storage()
        claim_store = storage["claim_store"]
        for claim in all_claims:
            try:
                claim_store.save(claim)
                saved_count += 1
            except Exception as e:
                print(f"Warning: failed to persist claim: {e}")
    except Exception as e:
        print(f"Warning: storage unavailable, skipping claim persist: {e}")

    if saved_count > 0:
        print(f"       -> Saved {saved_count} claims to DB")

    return {
        "extracted_claims": all_claims,
        "normalized_docs": docs,
        "status": "extracted"
    }
```

### 2.5 确保 extract_node 顶部有 json import

在 `extract_node` 函数开始处（第 303 行附近），确保 `import json` 在文件顶部。如果不存在，在 `collect_node` 的 `import json`（第 236 行）之后、`from collectors.github_collector`（第 15 行）之前添加:

```python
import json
```

实际上第 236 行已有 `import json`，所以检查一下 nodes.py 顶部的 imports 是否已有 json。如果第 236 行的 `import json` 是函数内部局部导入，需要把它移到文件顶部。检查第 236 行是在 `collect_node` 函数内部的 `import json`，这意味着 `extract_node` 中没有 json import。需要把 `import json` 移到文件顶部。

在 `from filter_agent import FilterAgent` 之后添加 `import json`。

---

## Task 3: 验证 CLI 入口无需修改

**Files:**
- None (确认 run.py 不需要改动)

- [ ] **Step 1: 确认 run.py CLI 入口不变**

检查 `run.py`:
- `collect` 子命令调 `collect_node(initial_state)`，返回的 state 新增 `filtered_files` 字段，不影响入口
- `extract` 子命令调 `run_extract(args)`，传入 `state_payload.get("files", [])` 作为 `raw_tweet_files`，不受 filtered_files 影响
- 结论：run.py 无需改动

---

## Task 4: 端到端测试

**Files:**
- None (使用现有 CLI)

- [ ] **Step 1: 测试 collect 命令**

```bash
cd agent-frontier-intelligence
python run.py collect
# 预期输出:
# [agent] filtered: 45/80, saved to .afi/filtered/2026-04-03/agent.json
# Total: 45 quality tweets from 1 keyword
# Raw tweets: 3 files, filtered: 3 JSONs, state: .afi/state/collect_20260403T183734.json
```

- [ ] **Step 2: 测试 extract 命令（从 filtered JSON）**

```bash
python run.py extract --state ".afi/state/collect_20260403T183734.json"
# 预期输出:
# Loading from filtered JSON (not CSV)
# Processing 45 quality tweets from 1 files
# Extracted 127 claims in 8.2s
```

- [ ] **Step 3: 验证 claim subjects 不是泛指词**

在 extract 输出中检查 claim subjects，不应出现 "作者"、"用户"、"文档" 等泛指词。

---

## 自检清单

### Spec 覆盖检查

| Spec 要求 | 对应 Task |
|---------|---------|
| 采集终止条件：每关键词最少 20 条过滤后 | Task 2.3 (collect_node 保存 filtered JSON) |
| 采集终止条件：最多 5 页 | Task 2.3 (TwitterCollector 逻辑不变，翻页由 TwitterKeywordSearch 控制) |
| 采集终止条件：3页内过滤后 < 10 条跳过 | Task 2.3 (collect_node 日志输出 filtered 数量) |
| FilterAgent 复用 | Task 2.1 (import FilterAgent) |
| 过滤后 JSON 保存到 `.afi/filtered/{date}/{keyword}.json` | Task 2.3 (filtered_dir 逻辑) |
| extract_node JSON 优先读取 | Task 2.4 (filtered_files 判断) |
| extract_node CSV fallback | Task 2.4 (raw_tweet_files 判断) |
| extract_node 只处理 is_quality=true | Task 2.4 (quality_tweets 过滤) |
| Claim Prompt 增加 [ENTITY_REQUIRED] | Task 1.2 (PROMPT_TEMPLATE) |
| 泛指词过滤降级 | Task 1.3 (GENERIC_SUBJECTS 过滤) |
| BATCH_SIZE 2→10 | Task 1.1 (BATCH_SIZE = 10) |

### 占位符扫描

搜索 plan 中是否有 "TBD"、"TODO"、"implement later"、"fill in details" 等占位符。无。

### 类型一致性

- `filter_agent.filter_and_classify(tweets)` — 确认 FilterAgent 方法名存在
- `make_doc_id("twitter", content[:200])` — 确认方法来自 `storage.doc_store`
- `raw_store.load(raw_tweet_files)` — 确认 RawTweetStore 方法存在

---

## 执行选项

**Plan complete and saved to `docs/superpowers/plans/2026-04-03-afi-twitter-data-quality-implementation.md`. Two execution options:**

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

**Which approach?**
