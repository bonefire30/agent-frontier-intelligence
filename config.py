"""
AFI (Agent Frontier Intelligence) - Configuration Module
收集AI Agent领域的前沿情报
"""

import os

# ========== Twitter Configuration ==========
# Cookie from information-process project
# Set TWITTER_COOKIE environment variable before running
TWITTER_COOKIE = os.getenv("TWITTER_COOKIE", "")

# Twitter crawler settings
TWITTER_CONFIG = {
    "target_count": 50,
    "min_per_keyword": 10,
    "max_keywords": 10,
    "delay_seconds": (3, 7),
    "max_days_ago": 14,  # Focus on recent tweets for freshness
}

# Twitter keywords (primary intelligence source)
TWITTER_KEYWORDS = [
    "AI agent",
    "agentic AI",
    "Claude MCP",
    "LangChain",
    "LlamaIndex",
    "autoGPT",
    "crewAI",
    "multi-agent",
    "tool use LLM",
    "OpenAI agents",
]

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
    "anthropics/claude-code",
    "langchain-ai/langchain",
    "run-llama/llama_index",
    "openai/openai-agents-python",
]

GITHUB_CONFIG = {
    "keywords": GITHUB_KEYWORDS,
    "repos": GITHUB_REPOS,
    "max_results_per_keyword": 20,
}

# ========== ArXiv Configuration ==========
# ArXiv search keywords (research-oriented, separate from Twitter)
# Keywords are intentionally narrow to avoid irrelevant papers (e.g. pulsar观测、量子蒙特卡洛)
ARXIV_KEYWORDS = [
    "multi-agent LLM",
    "agentic RAG",
    "LLM agent planning",
    "agentic AI framework",
    "MCP model context protocol",
    "LLM tool use agent",
    "multi-agent orchestration LLM",
    "agent memory system",
    "autonomous LLM agent",
    "agent workflow orchestration",
]

ARXIV_CONFIG = {
    "max_results_per_keyword": 10,
    "rate_limit_delay": 3.5,  # ArXiv limit: 3/sec, add 0.5s buffer
}

# ========== Database Configuration ==========
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME", "afi_intelligence"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("AFI_DB_PASSWORD", "123456"),
}

# ========== LLM Configuration ==========
# DeepSeek API key - MUST be set in environment variable
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")

# Lower temperature (0.3) for extraction consistency
LLM_CONFIG = {
    "provider": "deepseek",
    "model": "deepseek-chat",
    "temperature": 0.3,
    "max_tokens": 2000,
    "api_key": DEEPSEEK_API_KEY,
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
