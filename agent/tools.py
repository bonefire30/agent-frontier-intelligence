"""
Research Agent tools: JSON schemas + execution against storage layer.
Twitter pipeline data only (claims, docs, topics, memos).
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List

from storage import ClaimStore, DocStore, MemoStore, TopicStore

# OpenAI-compatible tool definitions for DeepSeek function calling
TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_claims",
            "description": (
                "Search structured claims extracted from Twitter intelligence. "
                "Use for questions about who did what, trends, and opinions. "
                "Supports time window and novelty filter."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Keyword to match in claim subject or content (ILIKE).",
                    },
                    "days": {
                        "type": "integer",
                        "description": "Only claims from the last N days. Default 14.",
                        "default": 14,
                    },
                    "novelty": {
                        "type": "string",
                        "enum": ["new", "evolving", "established"],
                        "description": "Optional: filter by novelty label.",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": (
                "Search raw tweet/document text in the database. "
                "Returns snippets; use get_document_detail for full text."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Keyword in raw_content.",
                    },
                    "days": {
                        "type": "integer",
                        "description": "Only docs collected in the last N days. Default 14.",
                        "default": 14,
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_document_detail",
            "description": "Load full raw text and metadata for one document by doc_id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "doc_id": {
                        "type": "string",
                        "description": "Document id from search_documents or claims.",
                    },
                },
                "required": ["doc_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_topic_trends",
            "description": (
                "Get frontier topic scores across weeks. "
                "If topic_name is empty, returns recent topic rows (broad overview)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "topic_name": {
                        "type": "string",
                        "description": "Fuzzy match on topic name; leave empty for recent topics list.",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max rows to return. Default 15.",
                        "default": 15,
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weekly_report",
            "description": "Load generated weekly memo markdown and summary for a given ISO week.",
            "parameters": {
                "type": "object",
                "properties": {
                    "week_id": {
                        "type": "string",
                        "description": "e.g. 2026-W14. Omit or empty for the latest stored memo.",
                    },
                },
                "required": [],
            },
        },
    },
]


def _fmt_search_claims(args: Dict[str, Any]) -> str:
    query = args.get("query") or ""
    days = int(args.get("days") or 14)
    novelty = args.get("novelty") or None
    if novelty not in (None, "new", "evolving", "established"):
        novelty = None
    try:
        claims = ClaimStore.search_advanced(
            keyword=query,
            days=days,
            novelty=novelty,
            limit=20,
        )
        if not claims:
            return f"未找到与 '{query}' 相关的 claims（最近 {days} 天）。"
        lines = []
        for c in claims:
            subj = c.get("subject", "?")
            content = (c.get("content") or "")[:200]
            pred = c.get("predicate") or ""
            url = c.get("source_url") or ""
            lines.append(
                f"- [{c.get('claim_id', '')}] {subj} / {pred}\n  {content}\n"
                f"  novelty={c.get('novelty')} | {c.get('created_at')} | url={url}"
            )
        return f"找到 {len(claims)} 条 claims:\n" + "\n".join(lines)
    except Exception as e:
        return f"search_claims 失败: {e}"


def _fmt_search_documents(args: Dict[str, Any]) -> str:
    query = args.get("query") or ""
    days = int(args.get("days") or 14)
    try:
        docs = DocStore.search(keyword=query, days=days, limit=10)
        if not docs:
            return f"未找到包含 '{query}' 的原始文档（最近 {days} 天）。"
        lines = []
        for d in docs:
            sid = d.get("doc_id", "")
            snip = (d.get("snippet") or "")[:300]
            lines.append(
                f"- doc_id={sid} type={d.get('source_type')} score={d.get('signal_score')}\n"
                f"  snippet: {snip}"
            )
        return f"找到 {len(docs)} 条文档:\n" + "\n".join(lines)
    except Exception as e:
        return f"search_documents 失败: {e}"


def _fmt_get_document_detail(args: Dict[str, Any]) -> str:
    doc_id = args.get("doc_id") or ""
    if not doc_id:
        return "缺少 doc_id。"
    try:
        doc = DocStore.get_by_id(doc_id)
        if not doc:
            return f"未找到文档: {doc_id}"
        raw = doc.get("raw_content") or ""
        if len(raw) > 8000:
            raw = raw[:8000] + "\n...(truncated)"
        return (
            f"doc_id={doc_id}\n"
            f"type={doc.get('source_type')} url={doc.get('source_url')}\n"
            f"published_at={doc.get('published_at')} collected_at={doc.get('collected_at')}\n"
            f"---\n{raw}"
        )
    except Exception as e:
        return f"get_document_detail 失败: {e}"


def _fmt_get_topic_trends(args: Dict[str, Any]) -> str:
    name = (args.get("topic_name") or "").strip()
    limit = int(args.get("limit") or 15)
    try:
        if name:
            rows = TopicStore.search_by_name(name, limit=limit)
        else:
            rows = TopicStore.load_recent(weeks=4)[:limit]
        if not rows:
            return "暂无主题趋势数据。"
        lines = []
        for r in rows:
            lines.append(
                f"- week={r.get('week_id')} topic={r.get('topic')} "
                f"score={r.get('signal_score')} claims={r.get('claims_count')}"
            )
        return f"主题趋势 ({len(rows)} 条):\n" + "\n".join(lines)
    except Exception as e:
        return f"get_topic_trends 失败: {e}"


def _fmt_get_weekly_report(args: Dict[str, Any]) -> str:
    week_id = (args.get("week_id") or "").strip()
    try:
        if not week_id:
            recent = MemoStore.list_memos(limit=1)
            if not recent:
                return "数据库中暂无周报。"
            week_id = recent[0].get("week_id") or ""
        memo = MemoStore.load(week_id)
        if not memo:
            return f"未找到周报: {week_id}"
        body = memo.get("memo_content") or ""
        if len(body) > 12000:
            body = body[:12000] + "\n...(truncated)"
        summary = memo.get("summary") or ""
        return (
            f"week_id={week_id}\n"
            f"summary:\n{summary}\n\n"
            f"memo:\n{body}"
        )
    except Exception as e:
        return f"get_weekly_report 失败: {e}"


_TOOL_EXECUTORS: Dict[str, Callable[[Dict[str, Any]], str]] = {
    "search_claims": _fmt_search_claims,
    "search_documents": _fmt_search_documents,
    "get_document_detail": _fmt_get_document_detail,
    "get_topic_trends": _fmt_get_topic_trends,
    "get_weekly_report": _fmt_get_weekly_report,
}


def execute_tool(name: str, arguments: Dict[str, Any]) -> str:
    """Run one tool by name; return observation string for the LLM."""
    fn = _TOOL_EXECUTORS.get(name)
    if not fn:
        return f"未知工具: {name}"
    if not isinstance(arguments, dict):
        try:
            arguments = json.loads(arguments) if isinstance(arguments, str) else {}
        except json.JSONDecodeError:
            arguments = {}
    return fn(arguments)
