"""
AFI Storage - Raw Tweet Store
Local filesystem persistence for raw tweets before LLM extraction.
Saves tweets with posted_at + collected_at timestamps for traceability.
"""

import json
import os
from datetime import datetime
from typing import List, Dict, Optional


class RawTweetStore:
    """
    Persists raw tweets to local filesystem.

    File layout:
        {afi_root}/raw_tweets/{date}/{keyword}.json

    Data format:
        {
            "keyword": "AI agent",
            "collected_at": "2026-04-03T10:30:00",
            "tweets": [
                {
                    "posted_at": "2026-04-02T08:15:00",
                    "content": "...",
                    "likes": 42,
                    "retweets": 10
                }
            ]
        }
    """

    def __init__(self, base_dir: str = None):
        """
        Initialize RawTweetStore.

        Args:
            base_dir: Root directory for raw_tweets. Defaults to {afi_root}/raw_tweets/.
        """
        if base_dir:
            self.base_dir = base_dir
        else:
            # Default: {afi_root}/raw_tweets/
            self.base_dir = os.path.join(
                os.path.dirname(os.path.dirname(__file__)), "raw_tweets"
            )

    def _file_path(self, keyword: str, date: str) -> str:
        """
        Build path for a keyword/date file.

        Args:
            keyword: Search keyword (used as filename)
            date: Date string YYYY-MM-DD

        Returns:
            Full path, e.g. raw_tweets/2026-04-03/ai-agent.json
        """
        # Sanitize keyword for filesystem safety
        safe_keyword = keyword.replace("/", "-").replace("\\", "-")
        dir_path = os.path.join(self.base_dir, date)
        file_name = f"{safe_keyword}.json"
        return os.path.join(dir_path, file_name)

    def save(self, keyword: str, tweets: List[Dict], date: str, force: bool = False) -> str:
        """
        Save tweets for a keyword/date. Idempotent unless force=True.

        Args:
            keyword: Search keyword
            tweets: List of tweet dicts with posted_at, content, likes, retweets
            date: Date string YYYY-MM-DD
            force: If True, overwrite existing file

        Returns:
            Path to saved file

        Raises:
            OSError: If directory creation or file write fails
        """
        file_path = self._file_path(keyword, date)

        # Check existence (idempotency)
        if not force and os.path.exists(file_path):
            return file_path

        # Ensure directory exists
        dir_path = os.path.dirname(file_path)
        os.makedirs(dir_path, exist_ok=True)

        collected_at = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        payload = {
            "keyword": keyword,
            "collected_at": collected_at,
            "tweets": tweets,
        }

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

        return file_path

    def exists(self, keyword: str, date: str) -> bool:
        """
        Check if tweets for keyword/date already exist.

        Args:
            keyword: Search keyword
            date: Date string YYYY-MM-DD

        Returns:
            True if file exists and is valid JSON
        """
        file_path = self._file_path(keyword, date)
        if not os.path.exists(file_path):
            return False
        try:
            with open(file_path, encoding="utf-8") as f:
                json.load(f)
            return True
        except (json.JSONDecodeError, OSError):
            return False

    def load(self, files: List[str]) -> List[Dict]:
        """
        Load tweets from a list of file paths.

        Args:
            files: List of full file paths (as returned by save())

        Returns:
            List of raw tweet dicts (with keyword, posted_at, content, likes, retweets)
            Returns empty list for missing files or JSON errors.
        """
        results = []
        for file_path in files:
            if not os.path.exists(file_path):
                continue
            try:
                with open(file_path, encoding="utf-8") as f:
                    payload = json.load(f)
                keyword = payload.get("keyword", "unknown")
                for tweet in payload.get("tweets", []):
                    tweet["keyword"] = keyword
                    results.append(tweet)
            except (json.JSONDecodeError, OSError) as e:
                print(f"Warning: failed to load {file_path}: {e}")
                continue
        return results

    def list_by_date(self, date: str) -> List[str]:
        """
        List all file paths for a given date.

        Args:
            date: Date string YYYY-MM-DD

        Returns:
            List of full file paths in that date directory
        """
        dir_path = os.path.join(self.base_dir, date)
        if not os.path.exists(dir_path):
            return []
        files = []
        for fname in os.listdir(dir_path):
            if fname.endswith(".json"):
                files.append(os.path.join(dir_path, fname))
        return files
