"""
AFI (Agent Frontier Intelligence) - Configuration Module
收集AI Agent领域的前沿情报
"""

import os

# ========== Twitter Configuration ==========
# Cookie from information-process project
# TODO: move to environment variable before committing to git
TWITTER_COOKIE = os.getenv("TWITTER_COOKIE", "guest_id_marketing=v1%3A176414018026434562; guest_id_ads=v1%3A176414018026434562; guest_id=v1%3A176414018026434562; personalization_id=\"v1_fkqhCXzC5DNkElEJ5cBB4A==\"; __cuid=6fe7a21a5e3a478cb9128c72bd6c0394; g_state={\"i_l\":0,\"i_ll\":1764140199038,\"i_b\":\"NNQL5wVol0DhDHLMNCX6o9r1qeu9ShI2NDSF2GccUMA\"}; kdt=ibpj1a1GJCvxvgneG3w2VuOyJrPJXRgQcSqr9hRJ; auth_token=62ac332ef69771ac0c46ffd320b70493b6792139; ct0=feeb30f91c927baba4b32080daceda2330392ffaac8bc7aa8d188c13243401fc5e0b2f82d32789ff0cd7474a55711c3a1094cac74a289cc531402e470f82fdb8105658bc3d3ffd06c02360482ff60e84; twid=u%3D1451173138138472453; lang=en; external_referer=padhuUp37zjgzgv1mFWxJ12Ozwit7owX|0|8e8t2xd8A2w%3D; _twitter_sess=BAh7CCIKZmxhc2hJQzonQWN0aW9uQ29udHJvbGxlcjo6Rmxhc2g6OkZsYXNo%250ASGFzaHsABjoKQHVzZWR7ADofbGFzdF9wYXNzd29yZF9jb25maXJtYXRpb24i%250AFTE3NzIwMjIwMzI5NDUwMDA6HnBhc3N3b3JkX2NvbmZpcm1hdGlvbl91aWQi%250AGDE0NTExNzMxMzgxMzg0NzI0NTM%253D--73735da20bbd8c5dfe7b6cab52d1788a54d6b36f; __cf_bm=EuDcPJ2KHINtIInlMS40XBJoyVIzbJnzzhKptVDswlQ-1772023186.6796317-1.0.1.1-qMRD639wBnBZoriVndC9HPuVfuXGXyiem1VzEdo37O7YZ.WWI2Oj2vW5DMH8omM5SDhhfah_lFi1y_lz9Zm_LSy89eXNn5bAzNSaCEQLjbBBLGhfsR4Vdyk5T4yYYrl7")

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
