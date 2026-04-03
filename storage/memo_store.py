"""
AFI Storage - Memo Store
Persistence for generated weekly memos.
"""

import json
from datetime import datetime
from typing import List, Optional

from storage.db import get_db, release_db, StorageError


def iso_week_id(dt: datetime = None) -> str:
    """
    Generate ISO week ID string (e.g., '2026-W14').
    """
    if dt is None:
        dt = datetime.now()
    year, week, _ = dt.isocalendar()
    return f"{year}-W{week:02d}"


def _parse_jsonb(val):
    """Parse JSONB value - psycopg2 deserializes automatically."""
    if val is None:
        return []
    if isinstance(val, list):
        return val
    return json.loads(val) if isinstance(val, str) else val


class MemoStore:
    """Store and retrieve generated weekly memos."""

    @staticmethod
    def save(
        week_id: str,
        memo_content: str,
        summary: str = "",
        topic_briefs: List[dict] = None,
        deep_analysis: List[dict] = None,
        topic: str = "Agent Engineering Frontier",
    ) -> str:
        """
        Save a weekly memo. Uses ON CONFLICT (week_id) to upsert.

        Args:
            week_id: ISO week string
            memo_content: Full memo text
            summary: Short summary (A类)
            topic_briefs: List of B类 briefs
            deep_analysis: List of C类 analyses
            topic: Topic string

        Returns:
            week_id

        Raises:
            StorageError: If save fails
        """
        conn = get_db()
        try:
            sql = """
            INSERT INTO weekly_memos
                (week_id, topic, memo_content, summary, topic_briefs, deep_analysis)
            VALUES
                (%(week_id)s, %(topic)s, %(memo_content)s, %(summary)s,
                 %(topic_briefs)s, %(deep_analysis)s)
            ON CONFLICT (week_id) DO UPDATE SET
                memo_content = EXCLUDED.memo_content,
                summary = EXCLUDED.summary,
                topic_briefs = EXCLUDED.topic_briefs,
                deep_analysis = EXCLUDED.deep_analysis
            """

            with conn.cursor() as cur:
                cur.execute(sql, {
                    "week_id": week_id,
                    "topic": topic,
                    "memo_content": memo_content,
                    "summary": summary,
                    "topic_briefs": json.dumps(topic_briefs or []),
                    "deep_analysis": json.dumps(deep_analysis or []),
                })
            conn.commit()
            return week_id
        except Exception as e:
            conn.rollback()
            raise StorageError(f"Failed to save memo: {e}") from e
        finally:
            release_db(conn)

    @staticmethod
    def load(week_id: str) -> Optional[dict]:
        """
        Load a memo for a specific week.

        Args:
            week_id: ISO week string

        Returns:
            Memo dict or None if not found
        """
        conn = get_db()
        try:
            sql = """
            SELECT week_id, topic, memo_content, summary, topic_briefs,
                   deep_analysis, created_at
            FROM weekly_memos
            WHERE week_id = %s
            """
            with conn.cursor() as cur:
                cur.execute(sql, (week_id,))
                row = cur.fetchone()

            if row is None:
                return None

            return {
                "week_id": row[0],
                "topic": row[1],
                "memo_content": row[2],
                "summary": row[3] or "",
                "topic_briefs": _parse_jsonb(row[4]),
                "deep_analysis": _parse_jsonb(row[5]),
                "created_at": row[6],
            }
        finally:
            release_db(conn)

    @staticmethod
    def list_memos(limit: int = 12) -> List[dict]:
        """
        List recent weekly memos.

        Args:
            limit: Maximum number to return

        Returns:
            List of memo dicts (without full memo_content)
        """
        conn = get_db()
        try:
            sql = """
            SELECT week_id, topic, summary, topic_briefs,
                   deep_analysis, created_at
            FROM weekly_memos
            ORDER BY week_id DESC
            LIMIT %s
            """
            with conn.cursor() as cur:
                cur.execute(sql, (limit,))
                rows = cur.fetchall()

            return [
                {
                    "week_id": row[0],
                    "topic": row[1],
                    "summary": row[2] or "",
                    "topic_briefs": _parse_jsonb(row[3]),
                    "deep_analysis": _parse_jsonb(row[4]),
                    "created_at": row[5],
                }
                for row in rows
            ]
        finally:
            release_db(conn)

    @staticmethod
    def exists(week_id: str) -> bool:
        """Check if a memo exists for the given week."""
        conn = get_db()
        try:
            sql = "SELECT 1 FROM weekly_memos WHERE week_id = %s"
            with conn.cursor() as cur:
                cur.execute(sql, (week_id,))
                return cur.fetchone() is not None
        finally:
            release_db(conn)
