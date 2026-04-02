"""
AFI Pipeline Nodes
Node functions for each stage of the AFI pipeline
"""

import uuid
import os
import sys
from datetime import datetime
from typing import List, Dict

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from collectors.github_collector import GitHubCollector
from normalization.deduplicator import Deduplicator
from extraction.claim_extractor import ClaimExtractor
from analysis.frontier_detector import FrontierTopicDetector
from analysis.analyzer import TopicAnalyzer
from analysis.builder_profiler import BuilderProfiler
from analysis.evolution_tracker import EvolutionTracker
from insight_generator import InsightGenerator, LLMClient
from output.weekly_memo import WeeklyMemoGenerator
from pipeline.state import AFIState

# Import config for Twitter settings
try:
    from config import TWITTER_COOKIE, TWITTER_CONFIG
except ImportError:
    TWITTER_COOKIE = os.getenv("TWITTER_COOKIE", "")
    TWITTER_CONFIG = {"target_count": 50, "min_per_keyword": 10, "max_keywords": 10}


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
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "information-process", "twitter"))
            from main import TwitterKeywordSearch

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
                            df = pd.read_csv(csv_path)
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
    Collection node - Collects intelligence from Twitter and GitHub.

    Args:
        state: Current AFI state

    Returns:
        Updated state with collected_docs
    """
    twitter_docs = TwitterCollector().collect()
    github_docs = GitHubCollector().collect()

    all_docs = twitter_docs + github_docs

    # Ensure run_id exists
    if not state.get("run_id"):
        state["run_id"] = f"run-{uuid.uuid4().hex[:12]}"

    return {
        "collected_docs": all_docs,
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
    Extraction node - Extracts claims from normalized documents.

    Args:
        state: Current AFI state with normalized_docs

    Returns:
        Updated state with extracted_claims
    """
    docs = state.get("normalized_docs", [])
    extractor = ClaimExtractor()
    all_claims = []

    for doc in docs:
        raw_content = doc.get("raw_content", "")
        if raw_content:
            try:
                claims = extractor.extract(raw_content)
                all_claims.extend(claims)
            except Exception as e:
                # Skip documents that fail extraction
                continue

    return {
        "extracted_claims": all_claims,
        "status": "extracted"
    }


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
