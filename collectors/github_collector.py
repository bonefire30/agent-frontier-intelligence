"""
GitHub Collector - Collects intelligence from GitHub REST API v3
Monitors releases, commits, and issues from configured repositories
With graceful degradation for sub-resource failures
"""

import os
import sys
import requests
from datetime import datetime
from typing import List, Optional, Tuple

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import GITHUB_TOKEN, GITHUB_KEYWORDS, GITHUB_REPOS


class GitHubCollector:
    """Collects intelligence from GitHub repositories with degradation handling"""

    BASE_URL = "https://api.github.com"

    def __init__(
        self,
        token: str = None,
        keywords: List[str] = None,
        repos: List[str] = None,
    ):
        """
        Initialize GitHub collector.

        Args:
            token: GitHub API token. Falls back to GITHUB_TOKEN env var.
            keywords: List of keywords to filter by. Falls back to GITHUB_KEYWORDS config.
            repos: List of repos to monitor (format: "owner/repo"). Falls back to GITHUB_REPOS config.
        """
        self.token = token if token is not None else GITHUB_TOKEN
        self.keywords = keywords if keywords is not None else GITHUB_KEYWORDS
        self.repos = repos if repos is not None else GITHUB_REPOS
        self.session = requests.Session()
        if self.token:
            self.session.headers.update({"Authorization": f"token {self.token}"})
        self.session.headers.update({
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "AFI-GitHub-Collector/1.0",
        })

    def collect(self) -> List[dict]:
        """
        Main entry point - collect all data from all configured repos.
        Implements graceful degradation: if one sub-resource fails, continue with others.

        Returns:
            List of IntelligenceDocument dicts
        """
        documents = []
        for repo in self.repos:
            owner, repo_name = self._parse_repo_url(repo)
            try:
                # Collect releases (highest priority - most signal-rich)
                releases = self._collect_releases_safe(owner, repo_name)
                for release in releases:
                    doc = self._convert_release_to_document(owner, repo_name, release)
                    if doc:
                        documents.append(doc)

                # Collect commits
                commits = self._collect_commits_safe(owner, repo_name)
                for commit in commits:
                    doc = self._convert_commit_to_document(owner, repo_name, commit)
                    if doc:
                        documents.append(doc)

                # Collect open issues
                issues = self._collect_issues_safe(owner, repo_name)
                for issue in issues:
                    doc = self._convert_issue_to_document(owner, repo_name, issue)
                    if doc:
                        documents.append(doc)
            except Exception as e:
                print(f"Error collecting from {owner}/{repo_name}: {e}")
                continue
        return documents

    def _collect_releases_safe(self, owner: str, repo: str) -> List[dict]:
        """
        Safely collect releases with degradation handling.

        Args:
            owner: Repository owner
            repo: Repository name

        Returns:
            List of release dicts, empty list on failure
        """
        try:
            return self.collect_releases(owner, repo)
        except Exception as e:
            print(f"Releases collection failed for {owner}/{repo}: {e}")
            return []

    def _collect_commits_safe(self, owner: str, repo: str) -> List[dict]:
        """
        Safely collect commits with degradation handling.

        Args:
            owner: Repository owner
            repo: Repository name

        Returns:
            List of commit dicts, empty list on failure
        """
        try:
            return self.collect_commits(owner, repo)
        except Exception as e:
            print(f"Commits collection failed for {owner}/{repo}: {e}")
            return []

    def _collect_issues_safe(self, owner: str, repo: str) -> List[dict]:
        """
        Safely collect issues with degradation handling.

        Args:
            owner: Repository owner
            repo: Repository name

        Returns:
            List of issue dicts, empty list on failure
        """
        try:
            return self.collect_issues(owner, repo)
        except Exception as e:
            print(f"Issues collection failed for {owner}/{repo}: {e}")
            return []

    def collect_releases(self, owner: str, repo: str) -> List[dict]:
        """
        Fetch releases from a repository.

        Args:
            owner: Repository owner
            repo: Repository name

        Returns:
            List of release dicts from GitHub API

        Raises:
            Exception: On API errors (caller handles degradation)
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/releases"
        response = self.session.get(url)
        response.raise_for_status()
        return response.json()

    def collect_commits(self, owner: str, repo: str, since: datetime = None) -> List[dict]:
        """
        Fetch commits from a repository.

        Args:
            owner: Repository owner
            repo: Repository name
            since: Only return commits after this datetime

        Returns:
            List of commit dicts from GitHub API

        Raises:
            Exception: On API errors (caller handles degradation)
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/commits"
        params = {}
        if since:
            params["since"] = since.isoformat()
        response = self.session.get(url, params=params)
        response.raise_for_status()
        commits = response.json()
        # Filter by keywords
        return [c for c in commits if self._filter_by_keywords(c.get("commit", {}).get("message", ""))]

    def collect_issues(self, owner: str, repo: str, since: datetime = None) -> List[dict]:
        """
        Fetch open issues from a repository.

        Args:
            owner: Repository owner
            repo: Repository name
            since: Only return issues updated after this datetime

        Returns:
            List of open issue dicts from GitHub API

        Raises:
            Exception: On API errors (caller handles degradation)
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/issues"
        params = {"state": "open", "sort": "updated", "per_page": 100}
        if since:
            params["since"] = since.isoformat()
        response = self.session.get(url, params=params)
        response.raise_for_status()
        issues = response.json()
        # Filter out pull requests (they appear in issues API)
        issues = [i for i in issues if "pull_request" not in i]
        # Filter by keywords
        return [i for i in issues if self._filter_by_keywords(i.get("title", "") + " " + i.get("body", ""))]

    def _filter_by_keywords(self, content: str) -> bool:
        """
        Check if content contains any of the configured keywords.

        Args:
            content: Text content to check

        Returns:
            True if any keyword is found, False otherwise
        """
        if not self.keywords:
            return True
        if content is None:
            return False
        content_lower = content.lower()
        return any(keyword.lower() in content_lower for keyword in self.keywords)

    @staticmethod
    def _parse_repo_url(repo: str) -> Tuple[str, str]:
        """
        Parse a repo string into owner and repo name.

        Args:
            repo: String in format "owner/repo"

        Returns:
            Tuple of (owner, repo_name)

        Raises:
            ValueError: If format is invalid
        """
        parts = repo.split("/")
        if len(parts) != 2:
            raise ValueError(f"Invalid repo format: {repo}. Expected 'owner/repo'")
        return parts[0], parts[1]

    def _convert_release_to_document(self, owner: str, repo: str, release: dict) -> Optional[dict]:
        """Convert a GitHub release to an IntelligenceDocument."""
        try:
            # Validate release has required fields
            if not isinstance(release, dict):
                return None

            tag = release.get("tag_name", "")
            name = release.get("name", "") or tag
            body = release.get("body", "") or ""
            published_at = release.get("published_at")
            if published_at:
                published_at = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
            else:
                published_at = datetime.now()

            return {
                "doc_id": f"github-{owner}-{repo}-release-{release.get('id', '')}",
                "source_id": f"{owner}/{repo}/release/{release.get('id', '')}",
                "source_type": "github",
                "source_url": release.get("html_url", f"https://github.com/{owner}/{repo}/releases/tag/{tag}"),
                "published_at": published_at,
                "collected_at": datetime.now(),
                "raw_content": f"{name}\n\n{body}",
                "entity_candidates": [],
                "topic_candidates": self._extract_topics(name + " " + body),
                "extracted_claims": [],
                "signal_score": 0.6,  # Releases are generally signal-rich
                "is_verified": False,
            }
        except Exception:
            return None

    def _convert_commit_to_document(self, owner: str, repo: str, commit: dict) -> Optional[dict]:
        """Convert a GitHub commit to an IntelligenceDocument."""
        try:
            if not isinstance(commit, dict):
                return None

            commit_data = commit.get("commit", {})
            message = commit_data.get("message", "")
            author_data = commit_data.get("author", {})
            sha = commit.get("sha", "")
            committed_at = author_data.get("date")
            if committed_at:
                committed_at = datetime.fromisoformat(committed_at.replace("Z", "+00:00"))
            else:
                committed_at = datetime.now()

            return {
                "doc_id": f"github-{owner}-{repo}-commit-{sha[:7]}",
                "source_id": f"{owner}/{repo}/commit/{sha}",
                "source_type": "github",
                "source_url": commit.get("html_url", f"https://github.com/{owner}/{repo}/commit/{sha}"),
                "published_at": committed_at,
                "collected_at": datetime.now(),
                "raw_content": message,
                "entity_candidates": [],
                "topic_candidates": self._extract_topics(message),
                "extracted_claims": [],
                "signal_score": 0.4,  # Commits are less signal-rich than releases
                "is_verified": False,
            }
        except Exception:
            return None

    def _convert_issue_to_document(self, owner: str, repo: str, issue: dict) -> Optional[dict]:
        """Convert a GitHub issue to an IntelligenceDocument."""
        try:
            if not isinstance(issue, dict):
                return None

            title = issue.get("title", "")
            body = issue.get("body", "") or ""
            issue_num = issue.get("number", "")
            created_at = issue.get("created_at")
            if created_at:
                created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            else:
                created_at = datetime.now()

            return {
                "doc_id": f"github-{owner}-{repo}-issue-{issue_num}",
                "source_id": f"{owner}/{repo}/issue/{issue_num}",
                "source_type": "github",
                "source_url": issue.get("html_url", f"https://github.com/{owner}/{repo}/issues/{issue_num}"),
                "published_at": created_at,
                "collected_at": datetime.now(),
                "raw_content": f"{title}\n\n{body}",
                "entity_candidates": [],
                "topic_candidates": self._extract_topics(title + " " + body),
                "extracted_claims": [],
                "signal_score": 0.5,  # Issues are moderately signal-rich
                "is_verified": False,
            }
        except Exception:
            return None

    def _extract_topics(self, content: str) -> List[str]:
        """
        Extract topic candidates from content based on keywords.

        Args:
            content: Text content

        Returns:
            List of matched keywords as topics (lowercase)
        """
        if not self.keywords:
            return []
        content_lower = content.lower()
        return [kw.lower() for kw in self.keywords if kw.lower() in content_lower]
