"""
ArXiv Collector - Collects paper titles and abstracts from ArXiv API.
Fetches via Atom Feed API, parses XML, writes directly to DocStore.
Fully decoupled from Twitter collector — independently testable.
"""

import os
import sys
import time
import hashlib
import requests
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Optional

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
try:
    from config import ARXIV_KEYWORDS, ARXIV_CONFIG
except ImportError:
    ARXIV_KEYWORDS = ["AI agent", "agentic AI"]
    ARXIV_CONFIG = {"max_results_per_keyword": 10, "rate_limit_delay": 3.5}

from storage.doc_store import DocStore


class ArxivCollector:
    """
    Fetches ArXiv paper titles + abstracts via Atom Feed API.
    Filters by keywords (separate from Twitter keywords).
    Writes directly to DocStore — no intermediate files.
    """

    ARXIV_NS = "http://www.w3.org/2005/Atom"
    ARXIV_EPRINT_NS = "http://arxiv.org/schemas/atom"

    def __init__(
        self,
        keywords: List[str] = None,
        max_results_per_keyword: int = None,
        rate_limit_delay: float = None,
    ):
        self.keywords = keywords or ARXIV_KEYWORDS
        self.max_results = (
            max_results_per_keyword
            or ARXIV_CONFIG.get("max_results_per_keyword", 10)
        )
        self.rate_limit_delay = (
            rate_limit_delay
            or ARXIV_CONFIG.get("rate_limit_delay", 3.5)
        )

    def collect(self) -> List[dict]:
        """
        Fetch title+abstract for each keyword.

        Returns:
            List of intelligence doc dicts (not yet written to DB).
        """
        docs = []
        for keyword in self.keywords:
            entries = self._fetch(keyword)
            for entry in entries:
                doc = self._parse_entry(entry, keyword)
                docs.append(doc)
            time.sleep(self.rate_limit_delay)

        return docs

    def collect_to_db(self) -> int:
        """
        Collect and write directly to DocStore.

        Returns:
            Count of docs successfully saved to DB.
        """
        docs = self.collect()
        saved = 0
        for doc in docs:
            try:
                DocStore().save(doc)
                saved += 1
            except Exception as e:
                print(f"Warning: failed to save doc {doc.get('doc_id', '')}: {e}")
        return saved

    def _fetch(self, keyword: str, retries: int = 3, backoff: float = 5.0) -> List[dict]:
        """
        GET ArXiv Atom feed for a keyword, return parsed entries.
        Retries on connection errors with exponential backoff.

        Args:
            keyword: Search term (URL-encoded automatically)
            retries: Number of retry attempts on connection failure
            backoff: Initial backoff delay in seconds (doubles each retry)

        Returns:
            List of entry dicts with title, summary, published, authors, arxiv_url.
        """
        import urllib.parse

        url = (
            "https://export.arxiv.org/api/query"
            f"?search_query=all:{urllib.parse.quote(keyword)}"
            f"&start=0&max_results={self.max_results}"
            "&sortBy=submittedDate&sortOrder=descending"
        )

        last_error = None
        for attempt in range(retries + 1):
            try:
                resp = requests.get(url, timeout=30)
                resp.raise_for_status()
                break
            except (requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout,
                    requests.exceptions.RequestException) as e:
                last_error = e
                if attempt < retries:
                    wait = backoff * (2 ** attempt)
                    print(f"       Warning: ArXiv API error (attempt {attempt+1}/{retries+1}): {e}")
                    print(f"       Retrying in {wait:.1f}s...")
                    time.sleep(wait)
                else:
                    print(f"       Error: ArXiv API failed after {retries+1} attempts: {e}")
                    return []

        if last_error is not None and 'resp' not in dir():
            return []

        root = ET.fromstring(resp.text)
        entries = []

        for entry in root.findall(f"{{{self.ARXIV_NS}}}entry"):
            title = entry.findtext(f"{{{self.ARXIV_NS}}}title", "")
            summary = entry.findtext(f"{{{self.ARXIV_NS}}}summary", "")
            published = entry.findtext(f"{{{self.ARXIV_NS}}}published", "")

            authors = [
                a.findtext(f"{{{self.ARXIV_NS}}}name", "")
                for a in entry.findall(f"{{{self.ARXIV_NS}}}author")
            ]

            arxiv_url = entry.findtext(f"{{{self.ARXIV_NS}}}id", "")

            # Skip entries without meaningful content
            if not title or not summary:
                continue

            entries.append({
                "title": title.strip().replace("\n", " "),
                "summary": summary.strip()[:500],  # Truncate to 500 chars
                "published": published.strip() if published else "",
                "authors": [a.strip() for a in authors if a.strip()],
                "arxiv_url": arxiv_url,
            })

        return entries

    def _parse_entry(self, entry: dict, keyword: str) -> dict:
        """
        Convert a parsed ArXiv entry to an intelligence doc.

        Args:
            entry: Dict with title, summary, published, authors, arxiv_url
            keyword: The keyword that matched this entry

        Returns:
            Intelligence doc dict ready for DocStore.save()
        """
        doc_id = f"arxiv-{hashlib.md5(entry['title'].encode()).hexdigest()[:12]}"

        raw_content = (
            f"Title: {entry['title']}\n"
            f"Authors: {', '.join(entry['authors'][:5])}"
            f"{' et al.' if len(entry['authors']) > 5 else ''}\n"
            f"Abstract: {entry['summary']}"
        )

        return {
            "doc_id": doc_id,
            "raw_content": raw_content,
            "source_type": "arxiv",
            "source_url": entry.get("arxiv_url", ""),
            "keyword": keyword,
            "topic_candidates": [keyword.lower()],
            "signal_score": 0.6,  # ArXiv papers have moderate baseline signal
            "published_at": entry.get("published", ""),
            "collected_at": datetime.now().isoformat(),
        }


if __name__ == "__main__":
    # Standalone test
    print("ArXiv Collector standalone test")
    print("=" * 50)

    collector = ArxivCollector()
    print(f"Keywords: {collector.keywords}")
    print(f"Max results per keyword: {collector.max_results}")
    print()

    docs = collector.collect()
    print(f"Collected {len(docs)} papers:")
    for doc in docs:
        print(f"  [{doc['keyword']}] {doc['raw_content'][:80]}...")

    print()
    print(f"Saving to DB...")
    saved = collector.collect_to_db()
    print(f"Saved {saved} papers to DB")
