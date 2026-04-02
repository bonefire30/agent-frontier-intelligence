"""
AFI (Agent Frontier Intelligence) - Configuration Module
收集AI Agent领域的前沿情报
"""

import os

# ========== Twitter Configuration ==========
# Cookie from information-process project
TWITTER_COOKIE = os.getenv("TWITTER_COOKIE", "")

# Twitter crawler settings
TWITTER_CONFIG = {
    "target_count": 50,
    "min_per_keyword": 10,
    "max_keywords": 10,
    "delay_seconds": (3, 7),
    "max_days_ago": 14,  # Focus on recent tweets for freshness
}

# ========== GitHub Configuration ==========
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")

GITHUB_KEYWORDS = [
    "agent",
    "langchain",
    "llamaindex",
    "mcp",
    "tool-use",
    "orchestration",
    "autonomous",
    "agentic",
    "AI agent",
]

# Whitelist of repos to monitor (format: "owner/repo")
GITHUB_REPOS = [
    "anthropic/anthropic-cookbook",
    "langchain-ai/langchain",
    "run-llama/llama_index",
    "modelcontextprotocol/spec",
    "openai/openai-agents-python",
    "multiagent-ai/crewai",
]

GITHUB_CONFIG = {
    "keywords": GITHUB_KEYWORDS,
    "repos": GITHUB_REPOS,
    "max_results_per_keyword": 20,
}

# ========== Database Configuration ==========
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME", "afi"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", ""),
}

# ========== LLM Configuration ==========
# Lower temperature (0.3) for extraction consistency
LLM_CONFIG = {
    "provider": "deepseek",
    "model": "deepseek-chat",
    "temperature": 0.3,
    "max_tokens": 2000,
}

# ========== Schedule Configuration ==========
SCHEDULE_CONFIG = {
    "weekly_memo": {
        "enabled": True,
        "day": "monday",  # Generate memo on Mondays
        "hour": 9,
        "minute": 0,
    },
    "daily_scrape": {
        "enabled": True,
        "hour": 8,
        "minute": 0,
    },
}

# ========== Scoring Configuration ==========
SCORING_CONFIG = {
    "novelty_weights": {
        "new": 1.0,
        "evolving": 0.6,
        "established": 0.3,
    },
    "signal_score_threshold": 0.5,
}
