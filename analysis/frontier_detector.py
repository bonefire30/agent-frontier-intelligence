"""
Frontier Topic Detection Module
Detects emerging frontier topics from intelligence documents
"""

from typing import List, Dict
from collections import defaultdict


class FrontierTopicDetector:
    """Detects frontier topics from recent intelligence documents."""

    def __init__(self, min_signal_score: float = 0.5):
        """
        Initialize the frontier topic detector.

        Args:
            min_signal_score: Minimum signal score threshold for a topic to be considered
        """
        self.min_signal_score = min_signal_score

    def detect(self, docs: List[Dict], top_n: int = 10) -> List[Dict]:
        """
        Detect frontier topics from recent docs.

        Args:
            docs: List of IntelligenceDocument dicts
            top_n: Maximum number of topics to return

        Returns:
            List of topic dicts with:
                - topic: topic name
                - signal_score: weighted score
                - evidence_count: number of docs
                - evidence_docs: list of doc_ids
        """
        if not docs:
            return []

        # Aggregate topics by frequency weighted by signal
        topic_data: Dict[str, Dict] = defaultdict(lambda: {
            "total_score": 0.0,
            "doc_ids": [],
            "count": 0
        })

        for doc in docs:
            # Get signal score, default to 0.5 if missing
            signal_score = doc.get("signal_score", 0.5)
            doc_id = doc.get("doc_id", "")

            # Get topic candidates
            topic_candidates = doc.get("topic_candidates", [])

            for topic in topic_candidates:
                topic_data[topic]["total_score"] += signal_score
                topic_data[topic]["doc_ids"].append(doc_id)
                topic_data[topic]["count"] += 1

        # Filter by min_signal_score and sort by total signal score
        topics = [
            {
                "topic": topic,
                "signal_score": data["total_score"],
                "evidence_count": data["count"],
                "evidence_docs": data["doc_ids"]
            }
            for topic, data in topic_data.items()
            if data["total_score"] >= self.min_signal_score
        ]

        # Sort by signal_score descending
        topics.sort(key=lambda x: x["signal_score"], reverse=True)

        return topics[:top_n]