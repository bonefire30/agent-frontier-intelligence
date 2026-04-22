"""
AFI Storage - Topic Store
Persistence for weekly frontier topics.
"""

from datetime import datetime
from typing import List, Optional

from storage.db import get_db, release_db, StorageError


def iso_week_id(dt: datetime = None) -> str:
    """
    Generate ISO week ID string (e.g., '2026-W14').

    Args:
        dt: datetime to convert. Defaults to now.

    Returns:
        ISO week string
    """
    if dt is None:
        dt = datetime.now()
    year, week, _ = dt.isocalendar()
    return f"{year}-W{week:02d}"


class TopicStore:
    """Store and retrieve weekly frontier topics."""

    @staticmethod
    def save(topics: List[dict], week_id: str = None) -> List[str]:
        """
        Save a list of topics for a given week. Uses ON CONFLICT upsert.

        Args:
            topics: List of topic dicts with keys: topic, signal_score, claims_count
            week_id: ISO week string (e.g., '2026-W14'). Defaults to current week.

        Returns:
            List of topic names saved

        Raises:
            StorageError: If save fails
        """
        if week_id is None:
            week_id = iso_week_id()

        conn = get_db()
        try:
            sql = """
            INSERT INTO weekly_topics
                (week_id, topic, signal_score, claims_count)
            VALUES
                (%(week_id)s, %(topic)s, %(signal_score)s, %(claims_count)s)
            ON CONFLICT (week_id, topic) DO UPDATE SET
                signal_score = EXCLUDED.signal_score,
                claims_count = EXCLUDED.claims_count
            """

            topic_names = []
            with conn.cursor() as cur:
                for t in topics:
                    cur.execute(sql, {
                        "week_id": week_id,
                        "topic": t["topic"],
                        "signal_score": t.get("signal_score", 0.0),
                        "claims_count": t.get("claims_count", 0),
                    })
                    topic_names.append(t["topic"])
            conn.commit()
            return topic_names
        except Exception as e:
            conn.rollback()
            raise StorageError(f"Failed to save topics: {e}") from e
        finally:
            release_db(conn)

    @staticmethod
    def load_recent(weeks: int = 4) -> List[dict]:
        """
        Load topics from the most recent N weeks.

        Args:
            weeks: Number of weeks to look back

        Returns:
            List of topic dicts with week_id, topic, signal_score, claims_count
        """
        conn = get_db()
        try:
            # Get current ISO year and week
            sql = """
            SELECT week_id, topic, signal_score, claims_count, created_at
            FROM weekly_topics
            ORDER BY week_id DESC, signal_score DESC
            LIMIT 100
            """
            with conn.cursor() as cur:
                cur.execute(sql)
                rows = cur.fetchall()

            return [
                {
                    "week_id": row[0],
                    "topic": row[1],
                    "signal_score": float(row[2]) if row[2] else 0.0,
                    "claims_count": row[3] or 0,
                    "created_at": row[4],
                }
                for row in rows
            ]
        finally:
            release_db(conn)

    @staticmethod
    def search_by_name(keyword: str, limit: int = 10) -> List[dict]:
        """
        Fuzzy search weekly topics by name across weeks.

        Args:
            keyword: ILIKE on topic column
            limit: Max rows

        Returns:
            List of topic dicts with week_id, topic, signal_score, claims_count, created_at
        """
        conn = get_db()
        try:
            pattern = f"%{keyword}%"
            sql = """
            SELECT week_id, topic, signal_score, claims_count, created_at
            FROM weekly_topics
            WHERE topic ILIKE %s
            ORDER BY week_id DESC, signal_score DESC
            LIMIT %s
            """
            with conn.cursor() as cur:
                cur.execute(sql, (pattern, limit))
                rows = cur.fetchall()

            return [
                {
                    "week_id": row[0],
                    "topic": row[1],
                    "signal_score": float(row[2]) if row[2] else 0.0,
                    "claims_count": row[3] or 0,
                    "created_at": row[4],
                }
                for row in rows
            ]
        finally:
            release_db(conn)

    @staticmethod
    def load_week(week_id: str) -> List[dict]:
        """
        Load all topics for a specific week.

        Args:
            week_id: ISO week string

        Returns:
            List of topic dicts
        """
        conn = get_db()
        try:
            sql = """
            SELECT week_id, topic, signal_score, claims_count, created_at
            FROM weekly_topics
            WHERE week_id = %s
            ORDER BY signal_score DESC
            """
            with conn.cursor() as cur:
                cur.execute(sql, (week_id,))
                rows = cur.fetchall()

            return [
                {
                    "week_id": row[0],
                    "topic": row[1],
                    "signal_score": float(row[2]) if row[2] else 0.0,
                    "claims_count": row[3] or 0,
                    "created_at": row[4],
                }
                for row in rows
            ]
        finally:
            release_db(conn)

    @staticmethod
    def get_latest_week_id() -> Optional[str]:
        """
        Get the most recent week_id in the database.

        Returns:
            ISO week string or None
        """
        conn = get_db()
        try:
            sql = "SELECT week_id FROM weekly_topics ORDER BY week_id DESC LIMIT 1"
            with conn.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
                return row[0] if row else None
        finally:
            release_db(conn)

    @staticmethod
    def count() -> int:
        """Return total topic count."""
        conn = get_db()
        try:
            sql = "SELECT COUNT(*) FROM weekly_topics"
            with conn.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
                return row[0] if row else 0
        finally:
            release_db(conn)

    @staticmethod
    def clear_all() -> int:
        """
        Delete all topics from the store.
        Used when switching data sources and regenerating from scratch.
        """
        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM weekly_topics")
            conn.commit()
            return cur.rowcount
        except Exception as e:
            conn.rollback()
            raise StorageError(f"Failed to clear topics: {e}") from e
        finally:
            release_db(conn)
