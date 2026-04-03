"""
Tests for GitHub Collector
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from collectors.github_collector import GitHubCollector


class TestGitHubCollectorInitialization:
    """Tests for GitHubCollector initialization"""

    def test_github_collector_initialization(self):
        """Test creating a GitHubCollector with explicit token"""
        collector = GitHubCollector(token="test-token")
        assert collector.token == "test-token"
        assert collector.session.headers["Authorization"] == "token test-token"

    def test_github_collector_with_custom_keywords(self):
        """Test creating a GitHubCollector with custom keywords"""
        keywords = ["agent", "langchain", "test"]
        collector = GitHubCollector(keywords=keywords)
        assert collector.keywords == keywords

    def test_github_collector_with_custom_repos(self):
        """Test creating a GitHubCollector with custom repos"""
        repos = ["test-owner/test-repo"]
        collector = GitHubCollector(repos=repos)
        assert collector.repos == repos

    def test_github_collector_default_values(self):
        """Test that collector uses config defaults when no args provided"""
        with patch('collectors.github_collector.GITHUB_TOKEN', 'env-token'):
            with patch('collectors.github_collector.GITHUB_KEYWORDS', ['kw1', 'kw2']):
                with patch('collectors.github_collector.GITHUB_REPOS', ['owner/repo']):
                    collector = GitHubCollector()
                    assert collector.token == 'env-token'
                    assert collector.keywords == ['kw1', 'kw2']
                    assert collector.repos == ['owner/repo']

    def test_github_collector_headers(self):
        """Test that collector sets proper headers"""
        collector = GitHubCollector(token="test-token")
        assert "Authorization" in collector.session.headers
        assert collector.session.headers["Accept"] == "application/vnd.github.v3+json"
        assert "User-Agent" in collector.session.headers


class TestParseRepoUrl:
    """Tests for _parse_repo_url static method"""

    def test_parse_simple_repo(self):
        """Test parsing a simple owner/repo format"""
        result = GitHubCollector._parse_repo_url("anthropic/claude-code")
        assert result == ("anthropic", "claude-code")

    def test_parse_repo_with_hyphens(self):
        """Test parsing repos with hyphens in names"""
        result = GitHubCollector._parse_repo_url("langchain-ai/langchain")
        assert result == ("langchain-ai", "langchain")

    def test_parse_repo_with_numbers(self):
        """Test parsing repos with numbers"""
        result = GitHubCollector._parse_repo_url("openai/openai-agents-python")
        assert result == ("openai", "openai-agents-python")

    def test_parse_invalid_repo_format(self):
        """Test that invalid format raises ValueError"""
        with pytest.raises(ValueError, match="Invalid repo format"):
            GitHubCollector._parse_repo_url("invalid-repo-string")


class TestFilterByKeywords:
    """Tests for _filter_by_keywords method"""

    def test_filter_by_keywords_with_match(self):
        """Test filtering content that contains a keyword"""
        collector = GitHubCollector(keywords=["agent", "langchain", "AI agent"])
        assert collector._filter_by_keywords("I built an agent using LangChain") == True

    def test_filter_by_keywords_with_ai_agent_match(self):
        """Test filtering content that contains 'AI agent'"""
        collector = GitHubCollector(keywords=["AI agent", "langchain"])
        assert collector._filter_by_keywords("New AI agent framework released") == True

    def test_filter_by_keywords_no_match(self):
        """Test filtering content that does not contain any keyword"""
        collector = GitHubCollector(keywords=["agent", "langchain"])
        assert collector._filter_by_keywords("I like pizza and coffee") == False

    def test_filter_by_keywords_case_insensitive(self):
        """Test that keyword matching is case insensitive"""
        collector = GitHubCollector(keywords=["Agent", "LangChain"])
        assert collector._filter_by_keywords("I built an AGENT using langchain") == True

    def test_filter_by_keywords_empty_keywords(self):
        """Test that empty keywords list returns True"""
        collector = GitHubCollector(keywords=[])
        assert collector._filter_by_keywords("Any content") == True

    def test_filter_by_keywords_none_content(self):
        """Test filtering with None content"""
        collector = GitHubCollector(keywords=["agent"])
        assert collector._filter_by_keywords(None) == False


class TestExtractTopics:
    """Tests for _extract_topics method"""

    def test_extract_topics_multiple_matches(self):
        """Test extracting multiple topics from content"""
        collector = GitHubCollector(keywords=["agent", "langchain", "mcp"])
        topics = collector._extract_topics("New agent feature in LangChain with MCP support")
        assert "agent" in topics
        assert "langchain" in topics
        assert "mcp" in topics

    def test_extract_topics_no_matches(self):
        """Test extracting topics when none match"""
        collector = GitHubCollector(keywords=["agent", "langchain"])
        topics = collector._extract_topics("Unrelated content about weather")
        assert len(topics) == 0

    def test_extract_topics_case_insensitive(self):
        """Test that topic extraction is case insensitive"""
        collector = GitHubCollector(keywords=["Agent", "LangChain"])
        topics = collector._extract_topics("I built an AGENT with LANGCHAIN")
        assert "agent" in topics
        assert "langchain" in topics


class TestConvertReleaseToDocument:
    """Tests for _convert_release_to_document method"""

    def test_convert_release_basic(self):
        """Test basic release conversion"""
        collector = GitHubCollector()
        release = {
            "id": 12345,
            "tag_name": "v1.0.0",
            "name": "Version 1.0 Release",
            "body": "New agent features",
            "html_url": "https://github.com/owner/repo/releases/tag/v1.0.0",
            "published_at": "2024-01-15T10:00:00Z",
        }
        doc = collector._convert_release_to_document("owner", "repo", release)

        assert doc["doc_id"] == "github-owner-repo-release-12345"
        assert doc["source_id"] == "owner/repo/release/12345"
        assert doc["source_type"] == "github"
        assert doc["source_url"] == "https://github.com/owner/repo/releases/tag/v1.0.0"
        assert "Version 1.0 Release" in doc["raw_content"]
        assert doc["signal_score"] == 0.6
        assert doc["is_verified"] == False

    def test_convert_release_without_name(self):
        """Test release conversion when name is empty"""
        collector = GitHubCollector()
        release = {
            "id": 12345,
            "tag_name": "v1.0.0",
            "name": "",
            "body": "Release body",
            "html_url": "https://github.com/owner/repo/releases/tag/v1.0.0",
            "published_at": "2024-01-15T10:00:00Z",
        }
        doc = collector._convert_release_to_document("owner", "repo", release)

        assert "v1.0.0" in doc["raw_content"]


class TestConvertCommitToDocument:
    """Tests for _convert_commit_to_document method"""

    def test_convert_commit_basic(self):
        """Test basic commit conversion"""
        collector = GitHubCollector()
        commit = {
            "sha": "abc123def456",
            "html_url": "https://github.com/owner/repo/commit/abc123def456",
            "commit": {
                "message": "Add agentic AI feature",
                "author": {
                    "name": "Test Author",
                    "date": "2024-01-15T10:00:00Z",
                },
            },
        }
        doc = collector._convert_commit_to_document("owner", "repo", commit)

        assert doc["doc_id"] == "github-owner-repo-commit-abc123d"
        assert doc["source_id"] == "owner/repo/commit/abc123def456"
        assert doc["source_type"] == "github"
        assert "Add agentic AI feature" in doc["raw_content"]
        assert doc["signal_score"] == 0.4


class TestConvertIssueToDocument:
    """Tests for _convert_issue_to_document method"""

    def test_convert_issue_basic(self):
        """Test basic issue conversion"""
        collector = GitHubCollector()
        issue = {
            "number": 42,
            "title": "Add support for AI agents",
            "body": "This issue proposes adding agent support",
            "html_url": "https://github.com/owner/repo/issues/42",
            "created_at": "2024-01-15T10:00:00Z",
        }
        doc = collector._convert_issue_to_document("owner", "repo", issue)

        assert doc["doc_id"] == "github-owner-repo-issue-42"
        assert doc["source_id"] == "owner/repo/issue/42"
        assert doc["source_type"] == "github"
        assert "Add support for AI agents" in doc["raw_content"]
        assert doc["signal_score"] == 0.5

    def test_convert_issue_with_empty_body(self):
        """Test issue conversion when body is empty"""
        collector = GitHubCollector()
        issue = {
            "number": 42,
            "title": "Bug report",
            "body": None,
            "html_url": "https://github.com/owner/repo/issues/42",
            "created_at": "2024-01-15T10:00:00Z",
        }
        doc = collector._convert_issue_to_document("owner", "repo", issue)

        assert "Bug report" in doc["raw_content"]


class TestCollectMethods:
    """Tests for collect_releases, collect_commits, and collect_issues methods"""

    @patch('collectors.github_collector.GITHUB_TOKEN', 'test-token')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['owner/repo'])
    def test_collect_releases(self):
        """Test that collect_releases fetches and parses API response correctly"""
        collector = GitHubCollector()

        mock_response = Mock()
        mock_response.json.return_value = [
            {
                "id": 12345,
                "tag_name": "v1.0.0",
                "name": "Version 1.0 Release",
                "body": "New agent features added",
                "html_url": "https://github.com/owner/repo/releases/tag/v1.0.0",
                "published_at": "2024-01-15T10:00:00Z",
            },
            {
                "id": 12346,
                "tag_name": "v1.1.0",
                "name": "Version 1.1 Release",
                "body": "Bug fixes",
                "html_url": "https://github.com/owner/repo/releases/tag/v1.1.0",
                "published_at": "2024-02-20T10:00:00Z",
            },
        ]
        mock_response.raise_for_status = Mock()

        with patch.object(collector.session, 'get', return_value=mock_response) as mock_get:
            releases = collector.collect_releases("owner", "repo")

            # Verify correct URL was called
            mock_get.assert_called_once_with("https://api.github.com/repos/owner/repo/releases")
            # Verify parsing
            assert len(releases) == 2
            assert releases[0]["id"] == 12345
            assert releases[0]["tag_name"] == "v1.0.0"
            assert releases[1]["id"] == 12346

    @patch('collectors.github_collector.GITHUB_TOKEN', 'test-token')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent', 'feature'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['owner/repo'])
    def test_collect_commits(self):
        """Test that collect_commits fetches, filters by keywords, and parses correctly"""
        collector = GitHubCollector()

        mock_response = Mock()
        mock_response.json.return_value = [
            {
                "sha": "abc123def456",
                "html_url": "https://github.com/owner/repo/commit/abc123def456",
                "commit": {
                    "message": "Add new agent feature",
                    "author": {"name": "Test Author", "date": "2024-01-15T10:00:00Z"},
                },
            },
            {
                "sha": "def789ghi012",
                "html_url": "https://github.com/owner/repo/commit/def789ghi012",
                "commit": {
                    "message": "Fix typo in README",
                    "author": {"name": "Test Author", "date": "2024-01-16T10:00:00Z"},
                },
            },
            {
                "sha": "ghi345jkl678",
                "html_url": "https://github.com/owner/repo/commit/ghi345jkl678",
                "commit": {
                    "message": "Add LangChain integration",
                    "author": {"name": "Test Author", "date": "2024-01-17T10:00:00Z"},
                },
            },
        ]
        mock_response.raise_for_status = Mock()

        with patch.object(collector.session, 'get', return_value=mock_response) as mock_get:
            commits = collector.collect_commits("owner", "repo")

            # Verify correct URL was called
            mock_get.assert_called_once()
            assert "https://api.github.com/repos/owner/repo/commits" in mock_get.call_args[0][0]
            # Verify filtering - should only return commits with matching keywords
            # "Add new agent feature" matches "agent" and "feature"
            # "Fix typo in README" matches nothing
            # "Add LangChain integration" matches nothing (keywords are agent/feature)
            assert len(commits) == 1
            assert commits[0]["sha"] == "abc123def456"

    @patch('collectors.github_collector.GITHUB_TOKEN', 'test-token')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent', 'mcp'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['owner/repo'])
    def test_collect_issues(self):
        """Test that collect_issues fetches, filters PRs and keywords, and parses correctly"""
        collector = GitHubCollector()

        mock_response = Mock()
        mock_response.json.return_value = [
            {
                "number": 42,
                "title": "Add support for AI agents",
                "body": "This implements agent support",
                "html_url": "https://github.com/owner/repo/issues/42",
                "created_at": "2024-01-15T10:00:00Z",
            },
            {
                "number": 43,
                "title": "Fix bug in parser",
                "body": "Something is wrong",
                "html_url": "https://github.com/owner/repo/issues/43",
                "created_at": "2024-01-16T10:00:00Z",
                "pull_request": {"url": "https://github.com/owner/repo/pull/43"},
            },
            {
                "number": 44,
                "title": "Add MCP server support",
                "body": "Implement MCP protocol",
                "html_url": "https://github.com/owner/repo/issues/44",
                "created_at": "2024-01-17T10:00:00Z",
            },
        ]
        mock_response.raise_for_status = Mock()

        with patch.object(collector.session, 'get', return_value=mock_response) as mock_get:
            issues = collector.collect_issues("owner", "repo")

            # Verify correct URL and params were called
            mock_get.assert_called_once()
            call_url = mock_get.call_args[0][0]
            call_params = mock_get.call_args[1]["params"]
            assert "https://api.github.com/repos/owner/repo/issues" in call_url
            assert call_params["state"] == "open"
            # Verify filtering - issue 43 should be filtered (it's a PR)
            # Issue 42 matches "agent"
            # Issue 44 matches "mcp"
            assert len(issues) == 2
            assert issues[0]["number"] == 42
            assert issues[1]["number"] == 44


class TestCollect:
    """Tests for collect method"""

    @patch('collectors.github_collector.GITHUB_TOKEN', '')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['test/repo'])
    def test_collect_empty_repo_list(self):
        """Test collect with empty repos list"""
        collector = GitHubCollector(repos=[])
        docs = collector.collect()
        assert docs == []

    @patch('collectors.github_collector.GITHUB_TOKEN', '')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['test/repo'])
    def test_collect_handles_api_error(self):
        """Test that collect handles API errors gracefully"""
        collector = GitHubCollector(repos=["invalid/repo"])

        with patch.object(collector.session, 'get') as mock_get:
            mock_response = Mock()
            mock_response.raise_for_status.side_effect = Exception("API Error")
            mock_get.return_value = mock_response

            # Should not raise, just continue
            docs = collector.collect()
            assert docs == []


class TestGitHubCollectorDegradation:
    """Tests for graceful degradation when sub-resources fail"""

    @patch('collectors.github_collector.GITHUB_TOKEN', 'test-token')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['owner/repo'])
    def test_releases_404_skips_and_continues(self):
        """Test that 404 on releases skips but continues with issues and commits."""
        collector = GitHubCollector()

        # Mock responses - releases fail with 404, others succeed
        mock_release_response = Mock()
        mock_release_response.raise_for_status.side_effect = Exception("404 Not Found")

        mock_commit_response = Mock()
        mock_commit_response.json.return_value = [
            {
                "sha": "abc123",
                "html_url": "https://github.com/owner/repo/commit/abc123",
                "commit": {
                    "message": "Add agent feature",
                    "author": {"name": "Test", "date": "2024-01-15T10:00:00Z"},
                },
            }
        ]
        mock_commit_response.raise_for_status = Mock()

        mock_issue_response = Mock()
        mock_issue_response.json.return_value = [
            {
                "number": 42,
                "title": "Add agent support",
                "body": "Implement agent features",
                "html_url": "https://github.com/owner/repo/issues/42",
                "created_at": "2024-01-15T10:00:00Z",
            }
        ]
        mock_issue_response.raise_for_status = Mock()

        # Use patch.object on the session's get method directly
        with patch.object(collector.session, 'get', side_effect=[
            mock_release_response,  # releases call
            mock_commit_response,   # commits call
            mock_issue_response,    # issues call
        ]):
            docs = collector.collect()

        # Should have 1 commit doc and 1 issue doc, but 0 release docs
        assert len(docs) == 2
        source_ids = [d["source_id"] for d in docs]
        assert any("commit" in s for s in source_ids)
        assert any("issue" in s for s in source_ids)
        assert not any("release" in s for s in source_ids)

    @patch('collectors.github_collector.GITHUB_TOKEN', 'test-token')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['owner/repo'])
    def test_all_3_sub_resources_fail_returns_empty(self):
        """Test that all 3 sub-resources failing returns empty list."""
        collector = GitHubCollector()

        # All calls fail
        mock_response = Mock()
        mock_response.raise_for_status.side_effect = Exception("API Error")

        with patch.object(collector.session, 'get', return_value=mock_response):
            docs = collector.collect()

        assert docs == []

    @patch('collectors.github_collector.GITHUB_TOKEN', 'test-token')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['owner/repo'])
    def test_malformed_release_returns_none(self):
        """Test that malformed release dict returns None and doesn't crash."""
        collector = GitHubCollector()

        # Mock a successful release call with malformed data
        mock_response = Mock()
        mock_response.json.return_value = [
            {"invalid": "release", "data": "missing required fields"}
        ]
        mock_response.raise_for_status = Mock()

        with patch.object(collector.session, 'get', return_value=mock_response):
            # Should not raise, malformed release returns None and is filtered
            docs = collector.collect()

        # All docs from malformed releases should be filtered out
        for doc in docs:
            assert doc is not None

    def test_convert_release_with_non_dict_returns_none(self):
        """Test that non-dict release returns None."""
        collector = GitHubCollector()
        result = collector._convert_release_to_document("owner", "repo", "not a dict")
        assert result is None

    def test_convert_commit_with_non_dict_returns_none(self):
        """Test that non-dict commit returns None."""
        collector = GitHubCollector()
        result = collector._convert_commit_to_document("owner", "repo", None)
        assert result is None

    def test_convert_issue_with_non_dict_returns_none(self):
        """Test that non-dict issue returns None."""
        collector = GitHubCollector()
        result = collector._convert_issue_to_document("owner", "repo", 123)
        assert result is None


class TestCollectSafeMethods:
    """Tests for _collect_*_safe methods"""

    @patch('collectors.github_collector.GITHUB_TOKEN', 'test-token')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['owner/repo'])
    def test_collect_releases_safe_returns_empty_on_error(self):
        """Test _collect_releases_safe returns empty list on error."""
        collector = GitHubCollector()

        mock_response = Mock()
        mock_response.raise_for_status.side_effect = Exception("404 Not Found")

        with patch.object(collector.session, 'get', return_value=mock_response):
            result = collector._collect_releases_safe("owner", "repo")
            assert result == []

    @patch('collectors.github_collector.GITHUB_TOKEN', 'test-token')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['owner/repo'])
    def test_collect_commits_safe_returns_empty_on_error(self):
        """Test _collect_commits_safe returns empty list on error."""
        collector = GitHubCollector()

        mock_response = Mock()
        mock_response.raise_for_status.side_effect = Exception("500 Server Error")

        with patch.object(collector.session, 'get', return_value=mock_response):
            result = collector._collect_commits_safe("owner", "repo")
            assert result == []

    @patch('collectors.github_collector.GITHUB_TOKEN', 'test-token')
    @patch('collectors.github_collector.GITHUB_KEYWORDS', ['agent'])
    @patch('collectors.github_collector.GITHUB_REPOS', ['owner/repo'])
    def test_collect_issues_safe_returns_empty_on_error(self):
        """Test _collect_issues_safe returns empty list on error."""
        collector = GitHubCollector()

        mock_response = Mock()
        mock_response.raise_for_status.side_effect = Exception("403 Forbidden")

        with patch.object(collector.session, 'get', return_value=mock_response):
            result = collector._collect_issues_safe("owner", "repo")
            assert result == []
