"""
Evolution Tracker Module
Tracks topic evolution over time and provides recommendations
"""

import re
from typing import List, Dict, Optional
from collections import defaultdict


class EvolutionTracker:
    """Tracks topic evolution over time and provides recommendations."""

    def __init__(self, trend_threshold: float = 0.2):
        """
        Initialize the evolution tracker.

        Args:
            trend_threshold: Percentage change threshold for trending (default 20%)
        """
        self.trend_threshold = trend_threshold

    def _parse_doc_id(self, doc_id: str) -> tuple:
        """
        Parse a doc_id to extract a human-readable title and source URL.

        Handles formats:
        - github-{org}-{repo}-{type}-{number} -> (title, source_url)
        - twitter-{hex} -> (title, "")
        - other -> (None, None)
        """
        if not doc_id:
            return None, None

        parts = doc_id.split("-")
        if len(parts) < 3:
            return None, None

        source_type = parts[0]

        if source_type == "github" and len(parts) >= 5:
            # github-{org}-{repo}-{type}-{number}
            # repo may contain underscores (e.g. "llama_index"), so rejoin parts[2:]
            # that are not the last two (dtype, number)
            org = parts[1]
            dtype = parts[-2]
            number = parts[-1]
            # parts[2] through parts[-3] are the repo name (may have underscores)
            repo_parts = parts[2:-2]
            repo = "_".join(repo_parts)
            title = f"{org}/{repo} {dtype} #{number}"
            source = f"https://github.com/{org}/{repo}/{dtype}s/{number}"
            return title, source

        elif source_type == "twitter" and len(parts) >= 2:
            hex_id = parts[1]
            return f"Twitter #{hex_id[:8]}", ""

        return None, None

    def track_topic_evolution(
        self, current_topics: List[Dict], previous_topics: List[Dict] = None
    ) -> Dict:
        """
        Track how topics evolved compared to previous period.

        Args:
            current_topics: List of topic dicts from FrontierTopicDetector
            previous_topics: Optional list of topics from previous week

        Returns:
            Evolution dict with:
            - emerging: topics that are NEW this period
            - trending_up: topics with increased signal
            - trending_down: topics with decreased signal
            - stable: topics maintaining similar signal
            - trending_direction: "increasing", "decreasing", "stable"
        """
        if not current_topics:
            return {
                "emerging": [],
                "trending_up": [],
                "trending_down": [],
                "stable": [],
                "trending_direction": "stable",
            }

        # Build lookup for previous topics
        prev_lookup: Dict[str, float] = {}
        if previous_topics:
            for t in previous_topics:
                prev_lookup[t["topic"]] = t.get("signal_score", 0.0)

        # Categorize current topics
        emerging: List[Dict] = []
        trending_up: List[Dict] = []
        trending_down: List[Dict] = []
        stable: List[Dict] = []

        for topic in current_topics:
            topic_name = topic["topic"]
            current_score = topic.get("signal_score", 0.0)

            if topic_name not in prev_lookup:
                # New topic
                emerging.append(topic)
            else:
                prev_score = prev_lookup[topic_name]
                if prev_score == 0:
                    change = 1.0 if current_score > 0 else 0.0
                else:
                    change = (current_score - prev_score) / prev_score

                if change > self.trend_threshold:
                    trending_up.append(topic)
                elif change < -self.trend_threshold:
                    trending_down.append(topic)
                else:
                    stable.append(topic)

        # Determine overall trend direction
        total_change = len(trending_up) - len(trending_down)
        if total_change > 0:
            trending_direction = "increasing"
        elif total_change < 0:
            trending_direction = "decreasing"
        else:
            trending_direction = "stable"

        return {
            "emerging": emerging,
            "trending_up": trending_up,
            "trending_down": trending_down,
            "stable": stable,
            "trending_direction": trending_direction,
        }

    def generate_recommended_reading(
        self, topics: List[Dict], docs: List[Dict], top_n: int = 5
    ) -> List[Dict]:
        """
        Generate recommended reading list based on topics.

        Args:
            topics: List of frontier topics
            docs: List of intelligence documents
            top_n: Number of recommendations to return

        Returns:
            List of reading recommendations:
            - title: doc title or topic name
            - reason: why this is recommended
            - source: source URL or "Generated insight"
            - relevance_score: 0.0 to 1.0
        """
        recommendations: List[Dict] = []

        if not docs:
            # Generate synthetic recommendations from topics
            for topic in topics[:top_n]:
                recommendations.append({
                    "title": topic.get("topic", "Unknown"),
                    "reason": f"Emerging topic with signal score {topic.get('signal_score', 0.0):.2f}",
                    "source": "Generated insight",
                    "relevance_score": min(1.0, topic.get("signal_score", 0.0) / 2.0),
                })
            return recommendations

        # Build topic relevance scores for each doc
        doc_scores: List[tuple] = []
        for doc in docs:
            doc_id = doc.get("doc_id", "")
            doc_topics = doc.get("topic_candidates", [])
            signal = doc.get("signal_score", 0.5)

            # Calculate relevance based on topic overlap
            relevance = 0.0
            matched_topics: List[str] = []
            for topic in topics:
                topic_name = topic.get("topic", "").lower()
                if any(topic_name in t.lower() or t.lower() in topic_name for t in doc_topics):
                    relevance += topic.get("signal_score", 0.0)
                    matched_topics.append(topic.get("topic", ""))

            relevance = relevance / max(1, len(topics)) if matched_topics else 0.0
            relevance = min(1.0, relevance)

            # Get title and source_url from doc fields
            title = doc.get("title") or ""
            source = doc.get("source_url") or ""

            # If no source_url, try parsing doc_id (claims lack source_url but have structured doc_id)
            if not source:
                parsed_title, parsed_source = self._parse_doc_id(doc_id)
                if parsed_title:
                    title = parsed_title
                if parsed_source:
                    source = parsed_source
                else:
                    source = doc.get("source_type", "Document")
                    if not title:
                        title = f"Document {doc_id}"

            recommendations.append({
                "title": title,
                "reason": f"Matches topics: {', '.join(matched_topics[:3])}" if matched_topics else "High signal document",
                "source": source,
                "relevance_score": relevance,
            })

        # Sort by relevance and return top_n
        recommendations.sort(key=lambda x: x["relevance_score"], reverse=True)
        return recommendations[:top_n]

    def generate_open_questions(
        self, claims: List[Dict], topics: List[Dict]
    ) -> List[Dict]:
        """
        Generate open questions/debates based on claims and topics.

        Args:
            claims: List of claims
            topics: List of frontier topics

        Returns:
            List of question dicts:
            - question: the open question
            - context: surrounding context
            - topics: related topics
        """
        questions: List[Dict] = []

        if not claims:
            return questions

        # Keywords that indicate open questions
        question_patterns = ["should", "could", "might", "how", "why", "whether", "?"]

        # Track conflicting claims by subject
        conflicts_by_subject: Dict[str, List[Dict]] = defaultdict(list)
        for claim in claims:
            subject = claim.get("subject", "")
            sentiment = claim.get("sentiment", "neutral")
            if subject:
                conflicts_by_subject[subject].append(claim)

        # Find conflicting claims (same subject, different sentiment)
        for subject, subject_claims in conflicts_by_subject.items():
            sentiments = [c.get("sentiment", "neutral") for c in subject_claims]
            if "positive" in sentiments and "negative" in sentiments:
                # Found a conflict
                positive_claims = [c for c in subject_claims if c.get("sentiment") == "positive"]
                negative_claims = [c for c in subject_claims if c.get("sentiment") == "negative"]

                question = f"Will {subject} succeed or face challenges?"
                questions.append({
                    "question": question,
                    "context": f"Positive view: {positive_claims[0].get('content', '')}. "
                               f"Negative view: {negative_claims[0].get('content', '')}",
                    "topics": [subject],
                })

        # Look for claims with question patterns
        for claim in claims:
            content = claim.get("content", "")
            content_lower = content.lower()

            # Check for question indicators
            is_question = any(pattern in content_lower for pattern in question_patterns)

            if is_question:
                subject = claim.get("subject", "")
                predicate = claim.get("predicate", "")

                question_text = content.strip()
                if not question_text.endswith("?"):
                    question_text = f"{question_text}?"

                # Find related topics
                related_topics = []
                for topic in topics:
                    topic_name = topic.get("topic", "").lower()
                    if topic_name in content_lower or subject.lower() in topic_name:
                        related_topics.append(topic.get("topic", ""))

                questions.append({
                    "question": question_text,
                    "context": f"{subject} {predicate}" if predicate else content,
                    "topics": related_topics if related_topics else [subject],
                })

        # Look for novelty="new" claims that represent emerging debates
        for claim in claims:
            novelty = claim.get("novelty", "")
            if novelty == "new":
                subject = claim.get("subject", "")
                content = claim.get("content", "")

                # Avoid duplicates
                if not any(q["question"].lower() == content.lower() for q in questions):
                    question = f"What will {subject} mean for the field?"
                    questions.append({
                        "question": question,
                        "context": content,
                        "topics": [subject] if subject else [],
                    })

        # Deduplicate and limit
        seen = set()
        unique_questions = []

        # Quality filters for questions
        twitter_id_re = re.compile(r"^twitter-[0-9a-f]{8,}$", re.IGNORECASE)

        for q in questions:
            question_text = q.get("question", "").strip()
            # Minimum length — short fragments are not real questions
            if len(question_text) < 15:
                continue
            # Must end with ? (real question)
            if not question_text.endswith("?"):
                continue
            # Filter out Twitter ID subjects in "Will X succeed..." format
            if question_text.startswith("Will ") and " succeed" in question_text.lower():
                subject = question_text.replace("Will ", "").split(" succeed")[0].strip().rstrip("?")
                if twitter_id_re.match(subject):
                    continue
            # Filter out if topics contain a Twitter ID
            topics = q.get("topics", [])
            if any(twitter_id_re.match(str(t)) for t in topics):
                continue

            key = question_text.lower()
            if key not in seen:
                seen.add(key)
                unique_questions.append(q)

        return unique_questions[:10]
