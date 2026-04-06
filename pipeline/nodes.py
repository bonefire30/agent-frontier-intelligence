"""
AFI Pipeline Nodes
Node functions for each stage of the AFI pipeline
"""

import uuid
import os
import sys
import json
from datetime import datetime
from typing import List, Dict

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Import FilterAgent from information-process for Twitter quality filtering
_afi_root = os.path.dirname(os.path.dirname(__file__))  # agent-frontier-intelligence/
_workspace_root = os.path.dirname(_afi_root)  # claudeCodeWorkSpace/
_information_process_path = os.path.join(_workspace_root, "information-process", "agents")
if _information_process_path not in sys.path:
    sys.path.insert(0, _information_process_path)
from filter_agent import FilterAgent

from collectors.github_collector import GitHubCollector
from normalization.deduplicator import Deduplicator
from extraction.claim_extractor import ClaimExtractor, _infer_topic_candidates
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

# Import config for Twitter settings
try:
    from config import TWITTER_COOKIE, TWITTER_CONFIG, TWITTER_KEYWORDS
except ImportError:
    TWITTER_COOKIE = os.getenv("TWITTER_COOKIE", "")
    TWITTER_CONFIG = {"target_count": 50, "min_per_keyword": 10, "max_keywords": 10}
    TWITTER_KEYWORDS = []

# Import storage (lazy init to avoid import errors when DB unavailable)
_storage = None


def _get_storage():
    """Lazy-load storage to avoid circular imports."""
    global _storage
    if _storage is None:
        from storage import DocStore, ClaimStore, TopicStore, MemoStore
        _storage = {"doc_store": DocStore, "claim_store": ClaimStore,
                    "topic_store": TopicStore, "memo_store": MemoStore}
    return _storage


def _tweets_for_filter_agent(tweets: List[Dict]) -> List[Dict]:
    """
    将 TwitterCollector 输出的字段格式转换为 FilterAgent 期望的格式。

    TwitterCollector 输出: content, posted_at, likes, retweets
    FilterAgent 期望:   内容, 时间, 点赞, 转发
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


class TwitterCollector:
    """
    Twitter Collector wrapper for AFI pipeline.
    Wraps the TwitterKeywordSearch from information-process project.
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
        Collect tweets and convert to IntelligenceDocument format.

        Returns:
            List of IntelligenceDocument dicts
        """
        if not self.cookie_str:
            # Return empty list if no cookie configured
            return []

        try:
            # Import here to avoid dependency issues if not available
            # information-process is a sibling of agent-frontier-intelligence, not inside it
            afi_root = os.path.dirname(os.path.dirname(__file__))  # AFI project root
            workspace_root = os.path.dirname(afi_root)  # claudeCodeWorkSpace/
            twitter_path = os.path.join(workspace_root, "information-process", "twitter")
            sys.path.insert(0, twitter_path)
            from main import TwitterKeywordSearch

            # Monkey-patch _log to handle Windows GBK encoding issues with emoji
            _original_log = TwitterKeywordSearch._log
            def _safe_log(self, level, msg):
                try:
                    _original_log(self, level, msg)
                except UnicodeEncodeError:
                    # On Windows, print may fail with GBK codec on emoji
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


def collect_node(state: AFIState) -> AFIState:
    """
    Collection node - Collects intelligence from Twitter and GitHub,
    persists raw tweets to local filesystem, and writes a state file
    for the extract stage.

    FilterAgent quality filtering is applied: tweets are classified and
    filtered, with filtered results saved as JSON for extract_node.

    Args:
        state: Current AFI state
        state["incremental"]: if True, only collect new docs (skip already-collected)

    Returns:
        Updated state with:
        - collected_docs: doc dicts (backward compat with existing pipeline)
        - raw_tweet_files: list of saved file paths (CSV)
        - filtered_files: list of filtered JSON file paths (new)
        - state_file: path to the state file written
    """
    twitter_docs = TwitterCollector(keywords=TWITTER_KEYWORDS).collect()
    # GitHub collection disabled — user prefers Twitter-only data
    github_docs = []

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

    # Group twitter docs by keyword (same fields TwitterCollector produces)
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

    # Initialize FilterAgent for quality filtering
    filter_config = {
        "max_days_ago": 90,
        "min_engagement": 1,
        "min_followers": 100,
        "min_insight_score": 4,
    }
    filter_agent = FilterAgent(config=filter_config)

    # Filter each keyword's tweets and save filtered JSONs
    filtered_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".afi", "filtered", date_str)
    os.makedirs(filtered_dir, exist_ok=True)

    for keyword, tweets in keyword_tweets.items():
        try:
            # Apply FilterAgent (needs Chinese field names: 内容, 时间, 点赞, 转发)
            mapped_tweets = _tweets_for_filter_agent(tweets)
            filtered_tweets = filter_agent.filter_and_classify(mapped_tweets)

            # Save filtered JSON
            keyword_filename = keyword.replace(" ", "_") + ".json"
            filtered_path = os.path.join(filtered_dir, keyword_filename)
            with open(filtered_path, "w", encoding="utf-8") as f:
                json.dump(filtered_tweets, f, ensure_ascii=False, indent=2)
            filtered_files.append(filtered_path)

            raw_count = len(tweets)
            filtered_count = len(filtered_tweets)
            print(f"       -> [{keyword}] filtered: {filtered_count}/{raw_count} tweets, saved to {filtered_path}")

            # Also save raw tweets as before (backward compat)
            try:
                file_path = raw_store.save(keyword, tweets, date_str, force=force)
                saved_files.append(file_path)
            except OSError as e:
                print(f"Warning: failed to save raw tweets for '{keyword}': {e}")
        except OSError as e:
            print(f"Warning: failed to filter/save tweets for '{keyword}': {e}")

    # Write state file for extract stage (includes both raw and filtered paths)
    state_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".afi", "state")
    os.makedirs(state_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    state_file = os.path.join(state_dir, f"collect_{timestamp}.json")
    state_payload = {
        "files": saved_files,
        "filtered_files": filtered_files,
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
        "filtered_files": filtered_files,  # new: filtered JSON paths for extract_node
        "state_file": state_file,
        "status": "collected"
    }


def normalize_node(state: AFIState) -> AFIState:
    """
    Normalization node - Deduplicates collected documents.

    Args:
        state: Current AFI state with collected_docs

    Returns:
        Updated state with normalized_docs
    """
    docs = state.get("collected_docs", [])
    dedup = Deduplicator()
    normalized = dedup.deduplicate(docs)

    return {
        "normalized_docs": normalized,
        "status": "normalized"
    }


def extract_node(state: AFIState) -> AFIState:
    """
    Extraction node - Extracts claims from documents using batch processing.
    Supports three modes (priority order):
    1. JSON mode: state["filtered_files"] contains filtered JSON paths (new preferred path)
       - Only processes tweets with is_quality=true
    2. File mode: state["raw_tweet_files"] contains CSV file paths (backward compat)
    3. Memory mode: state["normalized_docs"] contains doc dicts (existing pipeline)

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
                    # Extract keyword from filename (e.g., "agent.json" -> "agent")
                    keyword = os.path.basename(f).replace(".json", "").replace("_", " ")
                    # Tag each tweet with its keyword
                    for t in keyword_tweets:
                        t["keyword"] = keyword
                    # Only include is_quality=true tweets
                    quality_tweets = [t for t in keyword_tweets if t.get("is_quality", False)]
                    tweets.extend(quality_tweets)
                    total = len(keyword_tweets)
                    print(f"       -> Loaded {len(quality_tweets)}/{total} quality tweets from {os.path.basename(f)}")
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
                keyword = tweet.get("keyword", "")
                # Infer signal_score from engagement if available
                likes = tweet.get("点赞", 0) or tweet.get("likes", 0)
                retweets = tweet.get("转发", 0) or tweet.get("retweets", 0)
                engagement = likes + (retweets * 2)
                signal_score = min(0.9, 0.3 + (engagement / 1000))
                docs.append({
                    "doc_id": doc_id,
                    "raw_content": content,
                    "source_type": "twitter",
                    "keyword": keyword,
                    "topic_candidates": [keyword.lower()] if keyword else [],
                    "signal_score": signal_score,
                    "published_at": tweet.get("时间") or tweet.get("posted_at", ""),
                })
        print(f"       -> Processing {len(docs)} quality tweets for claim extraction")

        # Persist docs to doc_store (for analyzernode's from-db mode)
        saved_docs = 0
        try:
            storage = _get_storage()
            doc_store = storage["doc_store"]
            from datetime import datetime as dt
            for doc in docs:
                try:
                    # Parse published_at string to datetime if needed
                    published_at = doc.get("published_at", "")
                    if published_at and isinstance(published_at, str):
                        try:
                            published_at = dt.strptime(published_at, "%Y-%m-%d %H:%M:%S")
                        except ValueError:
                            published_at = dt.now()
                    else:
                        published_at = dt.now()
                    doc_store.save({
                        "doc_id": doc["doc_id"],
                        "source_type": doc.get("source_type", "twitter"),
                        "source_url": "",
                        "raw_content": doc.get("raw_content", ""),
                        "signal_score": doc.get("signal_score", 0.5),
                        "published_at": published_at,
                        "collected_at": dt.now(),
                    })
                    saved_docs += 1
                except Exception as e:
                    print(f"Warning: failed to persist doc {doc.get('doc_id', '')}: {e}")
            if saved_docs > 0:
                print(f"       -> Saved {saved_docs} docs to doc_store")
        except Exception as e:
            print(f"Warning: doc_store unavailable, skipping persist: {e}")

    elif raw_tweet_files and all(isinstance(f, str) for f in raw_tweet_files):
        # File mode: load from state files
        raw_store = RawTweetStore()
        tweets = raw_store.load(raw_tweet_files)
        source_description = f"{len(raw_tweet_files)} files ({len(tweets)} tweets)"
        print(f"       -> Loading tweets from {source_description}")

        # Convert tweets to doc dicts for processing
        docs = []
        for tweet in tweets:
            content = tweet.get("content", "")
            if content:
                keyword = tweet.get("keyword", "")
                docs.append({
                    "doc_id": make_doc_id("twitter", content[:200]),
                    "raw_content": content,
                    "source_type": "twitter",
                    "keyword": keyword,
                    "topic_candidates": [keyword.lower()] if keyword else [],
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

    # Collect all (doc_id, raw_content, signal_score) tuples for batch processing
    doc_id_contents = []
    for doc in docs_to_process:
        raw_content = doc.get("raw_content", "")
        if raw_content:
            doc_id_contents.append((doc.get("doc_id", ""), raw_content, doc.get("signal_score", 0.5)))

    # Batch extraction
    if doc_id_contents:
        try:
            batch_results = extractor.extract_batch(doc_id_contents)
            # Check if batch results are all empty (LLM returned empty for all)
            if batch_results and all(len(r) == 0 for r in batch_results):
                print(f"       -> All batch results empty, falling back to individual extraction")
                for doc_id, raw_content, _ in doc_id_contents:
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
            for doc_id, raw_content, _ in doc_id_contents:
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


def analyze_node(state: AFIState) -> AFIState:
    """
    Analysis node - Correlates, aggregates, scores, and detects trends.
    If state["from_db"] is True, loads recent claims from DB to merge.
    """
    docs = state.get("normalized_docs", [])
    claims = state.get("extracted_claims", [])
    frontier_topics = state.get("frontier_topics", [])

    # Load historical claims from DB if --from-db
    historical_claims = []
    historical_topics = []
    if state.get("from_db"):
        try:
            storage = _get_storage()
            historical_claims = storage["claim_store"].get_recent(limit=500)
            historical_topics = storage["topic_store"].load_recent(weeks=4)
            print(f"       -> Loaded {len(historical_claims)} historical claims, "
                  f"{len(historical_topics)} historical topics from DB")
        except Exception as e:
            print(f"Warning: failed to load from DB: {e}")

    # Merge historical with new
    all_claims = historical_claims + claims

    # 如果没有 frontier_topics，从 docs 生成
    if not frontier_topics:
        detector = FrontierTopicDetector()
        if docs:
            # Fresh docs available (normal pipeline run)
            frontier_topics = detector.detect(docs, top_n=10)
        elif all_claims and len(all_claims) > 0:
            # No fresh docs but have claims in DB (--from-db mode):
            # Convert claims to pseudo-docs for topic detection
            pseudo_docs = []
            for claim in all_claims[:500]:
                content = claim.get("content", "")
                topic_candidates = claim.get("topic_candidates", [])
                if not topic_candidates and content:
                    # Infer topic_candidates from claim content
                    topic_candidates = _infer_topic_candidates(content)
                if content:
                    pseudo_docs.append({
                        "doc_id": claim.get("doc_id", f"claim-{hash(content[:50]) % 999999}"),
                        "signal_score": 0.5,
                        "topic_candidates": topic_candidates,
                    })
            if pseudo_docs:
                frontier_topics = detector.detect(pseudo_docs, top_n=10)
                print(f"       -> Detected {len(frontier_topics)} topics from {len(pseudo_docs)} historical claims")

    # 如果仍然没有 frontier_topics，用 historical topics 作为 fallback
    if not frontier_topics and historical_topics:
        # 去重：每个 topic 只保留最近一周的数据（list 已按 week DESC 排序）
        seen = set()
        unique_topics = []
        for t in historical_topics:
            topic_name = t.get("topic", "")
            if topic_name and topic_name not in seen:
                seen.add(topic_name)
                unique_topics.append({
                    "topic": topic_name,
                    "signal_score": t.get("signal_score", 0.5)
                })
        frontier_topics = unique_topics
        print(f"       -> Using {len(frontier_topics)} historical topics as base (deduped from {len(historical_topics)})")

    analyzer = TopicAnalyzer()

    # 关联 claims ↔ topics（附上 raw_content 以便生成深度分析上下文）
    topic_claims = analyzer.correlate_claims_with_topics(frontier_topics, all_claims, docs=docs)

    # 聚合相似 claims
    aggregated_claims = analyzer.aggregate_claims(all_claims)

    # 计算 topic 信号分
    topic_scores = analyzer.calculate_topic_scores(
        frontier_topics, aggregated_claims, docs
    )

    # 趋势检测（previous from historical topics if available）
    previous_topics = state.get("previous_topic_scores", [])
    if not previous_topics and historical_topics:
        previous_topics = historical_topics
    trends = analyzer.detect_trends(topic_scores, previous_topics)

    # Builder updates - pass claims so profiler can extract from Twitter subject/predicate
    profiler = BuilderProfiler()
    builder_updates = profiler.get_builder_updates(docs, top_n=10, claims=all_claims)

    # Persist topics to DB
    if topic_scores:
        try:
            storage = _get_storage()
            from storage.topic_store import iso_week_id
            week_id = iso_week_id()
            storage["topic_store"].save(topic_scores, week_id=week_id)
            print(f"       -> Saved {len(topic_scores)} topics to DB for {week_id}")
        except Exception as e:
            print(f"Warning: failed to persist topics: {e}")

    return {
        "frontier_topics": topic_scores,
        "topic_claims": topic_claims,
        "aggregated_claims": aggregated_claims,
        "trends": trends,
        "builder_updates": builder_updates,
        "status": "analyzed"
    }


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


def output_node(state: AFIState) -> AFIState:
    """
    Output node - Generates weekly memo and persists it to DB.

    Args:
        state: Current AFI state with insights generated

    Returns:
        Updated state with weekly_memo
    """
    memo_gen = WeeklyMemoGenerator()

    # 提取 EvolutionTracker 的推荐阅读和开放问题
    # Use topic_claims (flattened) instead of normalized_docs since in --from-db mode
    # normalized_docs is empty but topic_claims contains real claim data with topic_candidates
    topic_claims = state.get("topic_claims", {})
    flattened_claims = []
    for claims in topic_claims.values():
        flattened_claims.extend(claims)

    tracker = EvolutionTracker()
    recommended_reading = tracker.generate_recommended_reading(
        state.get("frontier_topics", []),
        flattened_claims,
        top_n=5
    )
    open_questions = tracker.generate_open_questions(
        state.get("aggregated_claims", []),
        state.get("frontier_topics", [])
    )

    # Fix 3: Evidence-Backed Insights from aggregated_claims
    aggregated = state.get("aggregated_claims", [])
    if aggregated:
        top_claims = sorted(aggregated, key=lambda c: c.get("count", 1), reverse=True)[:8]
        insights = [
            {
                "insight": f"{c.get('subject', '?')}: {c.get('content', '')}",
                "evidence": [c.get("doc_id", "")]
            }
            for c in top_claims if c.get("subject")
        ]
    else:
        insights = []

    memo = memo_gen.generate(
        topics=state.get("frontier_topics", []),
        builder_updates=state.get("builder_updates", []),
        insights=insights,
        recommended_reading=recommended_reading,
        open_questions=open_questions,
        weekly_summary=state.get("weekly_summary", ""),
        topic_briefs=state.get("topic_briefs", []),
        deep_analysis=state.get("deep_analysis", []),
        trends=state.get("trends", [])
    )

    # Persist memo to DB
    try:
        storage = _get_storage()
        from storage.memo_store import iso_week_id
        week_id = iso_week_id()
        storage["memo_store"].save(
            week_id=week_id,
            memo_content=memo,
            summary=state.get("weekly_summary", ""),
            topic_briefs=state.get("topic_briefs", []),
            deep_analysis=state.get("deep_analysis", []),
        )
        print(f"       -> Saved memo to DB for {week_id}")
    except Exception as e:
        print(f"Warning: failed to persist memo: {e}")

    return {
        "weekly_memo": memo,
        "status": "completed"
    }
