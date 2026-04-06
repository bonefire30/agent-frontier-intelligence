from typing import List, Dict
from collections import Counter

class TopicAnalyzer:
    """Intelligence System 的分析模块 - 关联、聚合、评分、趋势"""

    def correlate_claims_with_topics(
        self, topics: List[Dict], claims: List[Dict], docs: List[Dict] = None
    ) -> Dict[str, List[Dict]]:
        """
        把 claims 归到对应 topic 下，并附上每条 claim 对应的原文片段（raw_content）。

        Args:
            topics: List of topic dicts
            claims: List of claim dicts
            docs: Optional list of doc dicts (used to look up raw_content for each claim)

        Returns:
            Dict mapping topic name -> list of claims (each claim may include raw_content)
        """
        topic_claims = {t["topic"]: [] for t in topics}
        topic_lower = {t["topic"].lower(): t["topic"] for t in topics}

        # Build doc_id -> raw_content lookup
        doc_content: Dict[str, str] = {}
        if docs:
            for d in docs:
                doc_id = d.get("doc_id", "")
                raw = d.get("raw_content", "")
                if doc_id and raw:
                    doc_content[doc_id] = raw

        for claim in claims:
            # Attach raw_content from original doc if available
            enriched = dict(claim)
            doc_id = claim.get("doc_id", "")
            if doc_id and doc_id in doc_content and not enriched.get("raw_content"):
                enriched["raw_content"] = doc_content[doc_id]

            claim_topics = enriched.get("topic_candidates", [])
            claim_text = enriched.get("content", "").lower()

            for ct in claim_topics:
                if ct in topic_lower:
                    topic_claims[topic_lower[ct]].append(enriched)

            for t_lower, t_orig in topic_lower.items():
                if t_lower in claim_text:
                    if enriched not in topic_claims[t_orig]:
                        topic_claims[t_orig].append(enriched)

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