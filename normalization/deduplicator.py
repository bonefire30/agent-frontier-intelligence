"""
Deduplicator Module - Exact and Near-Duplicate Detection
"""

import re
from typing import List, Dict


# Punctuation characters to strip from words
PUNCTUATION = r'[.,!?;:\'\"()\[\]{}—–-]+'

# Common stop words to remove for similarity computation
STOP_WORDS = {
    'i', 'me', 'my', 'myself', 'we', 'our', 'ours', 'ourselves', 'you', "you're",
    "you've", "you'll", "you'd", 'your', 'yours', 'yourself', 'yourselves',
    'he', 'him', 'his', 'himself', 'she', "she's", 'her', 'hers', 'herself',
    'it', "it's", 'its', 'itself', 'they', 'them', 'their', 'theirs', 'themselves',
    'what', 'which', 'who', 'whom', 'this', 'that', "that'll", 'these', 'those',
    'am', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had',
    'having', 'do', 'does', 'did', 'doing', 'a', 'an', 'the', 'and', 'but', 'if',
    'or', 'because', 'as', 'until', 'while', 'of', 'at', 'by', 'for', 'with',
    'about', 'against', 'between', 'into', 'through', 'during', 'before', 'after',
    'above', 'below', 'to', 'from', 'up', 'down', 'in', 'out', 'on', 'off', 'over',
    'under', 'again', 'further', 'then', 'once', 'here', 'there', 'when', 'where',
    'why', 'how', 'all', 'each', 'few', 'more', 'most', 'other', 'some', 'such',
    'no', 'nor', 'not', 'only', 'own', 'same', 'so', 'than', 'too', 'very', 's',
    't', 'can', 'will', 'just', 'don', "don't", 'should', "should've", 'now', 'd',
    'll', 'm', 'o', 're', 've', 'y', 'ain', 'aren', "aren't", 'couldn', "couldn't",
    'didn', "didn't", 'doesn', "doesn't", 'hadn', "hadn't", 'hasn', "hasn't",
    'haven', "haven't", 'isn', "isn't", 'ma', 'mightn', "mightn't", 'mustn',
    "mustn't", 'needn', "needn't", 'shan', "shan't", 'shouldn', "shouldn't",
    'wasn', "wasn't", 'weren', "weren't", 'won', "won't", 'wouldn', "wouldn't",
}


class Deduplicator:
    """Detects and removes exact and near-duplicate documents."""

    def __init__(self, similarity_threshold: float = 0.85):
        """
        Initialize deduplicator.

        Args:
            similarity_threshold: Threshold for near-duplicate detection (0.0 to 1.0).
                                 Documents with similarity >= threshold are considered near-duplicates.
        """
        self.similarity_threshold = similarity_threshold

    def deduplicate(self, docs: List[Dict]) -> List[Dict]:
        """
        Remove exact and near-duplicate documents.

        Args:
            docs: List of IntelligenceDocument dicts

        Returns:
            Deduplicated list of documents, preserving first occurrence order.
        """
        if not docs:
            return []

        # Step 1: Exact deduplication based on raw_content
        seen_content = set()
        exact_deduped = []
        for doc in docs:
            content = doc.get("raw_content", "")
            if content not in seen_content:
                seen_content.add(content)
                exact_deduped.append(doc)

        # Step 2: Near-duplicate detection
        near_deduped = []
        for doc in exact_deduped:
            content = doc.get("raw_content", "")
            is_near_duplicate = False

            for kept_doc in near_deduped:
                kept_content = kept_doc.get("raw_content", "")
                similarity = self._compute_similarity(content, kept_content)
                if similarity >= self.similarity_threshold:
                    is_near_duplicate = True
                    break

            if not is_near_duplicate:
                near_deduped.append(doc)

        return near_deduped

    def _compute_similarity(self, text1: str, text2: str) -> float:
        """
        Compute similarity between two texts using Jaccard word overlap.

        Args:
            text1: First text
            text2: Second text

        Returns:
            Similarity score between 0.0 and 1.0
        """
        if not text1 or not text2:
            return 0.0

        # Tokenize by whitespace, lowercase, strip punctuation, and remove stop words
        words1 = set(re.sub(PUNCTUATION, '', text1.lower()).split()) - STOP_WORDS
        words2 = set(re.sub(PUNCTUATION, '', text2.lower()).split()) - STOP_WORDS

        # Compute Jaccard similarity: |intersection| / |union|
        intersection = words1 & words2
        union = words1 | words2

        if not union:
            return 0.0

        return len(intersection) / len(union)
