"""
AFI Storage - Document Store
Persistence for raw collected documents (docs).
"""

import hashlib
import json
from datetime import datetime
from typing import List, Optional

from storage.db import get_db, release_db, StorageError


def make_doc_id(source_type: str, source_url: str) -> str:
    """
    Generate a deterministic doc_id from source_type + source_url.

    Args:
        source_type: e.g., "github", "twitter"
        source_url: The document URL

    Returns:
        SHA256 hash string (hex, 64 chars)
    """
    raw = f"{source_type}:{source_url}"
    return hashlib.sha256(raw.encode()).hexdigest()


class DocStore:
    """Store and retrieve collected intelligence documents."""

    @staticmethod
    def save(doc: dict) -> str:
        """
        Save a document. Uses ON CONFLICT to upsert by doc_id.

        Args:
            doc: dict with keys:
                 source_type, source_url, raw_content, signal_score,
                 published_at, collected_at (optional)

        Returns:
            The doc_id

        Raises:
            StorageError: If save fails
        """
        conn = get_db()
        try:
            doc_id = doc.get("doc_id") or make_doc_id(
                doc["source_type"], doc["source_url"]
            )

            sql = """
            INSERT INTO intelligence_documents
                (doc_id, source_id, source_type, source_url, raw_content, signal_score,
                 published_at, collected_at)
            VALUES
                (%(doc_id)s, %(source_id)s, %(source_type)s, %(source_url)s, %(raw_content)s,
                 %(signal_score)s, %(published_at)s, %(collected_at)s)
            ON CONFLICT (doc_id) DO UPDATE SET
                raw_content = EXCLUDED.raw_content,
                signal_score = EXCLUDED.signal_score
            """

            with conn.cursor() as cur:
                cur.execute(sql, {
                    "doc_id": doc_id,
                    "source_id": doc.get("source_id") or doc_id,
                    "source_type": doc["source_type"],
                    "source_url": doc.get("source_url", ""),
                    "raw_content": doc.get("raw_content", ""),
                    "signal_score": doc.get("signal_score", 0.5),
                    "published_at": doc.get("published_at") or datetime.now(),
                    "collected_at": doc.get("collected_at") or datetime.now(),
                })
            conn.commit()
            return doc_id
        except Exception as e:
            conn.rollback()
            raise StorageError(f"Failed to save doc: {e}") from e
        finally:
            release_db(conn)

    @staticmethod
    def save_batch(docs: List[dict]) -> List[str]:
        """
        Save multiple documents efficiently.

        Args:
            docs: List of document dicts

        Returns:
            List of doc_ids saved
        """
        doc_ids = []
        for doc in docs:
            doc_ids.append(DocStore.save(doc))
        return doc_ids

    @staticmethod
    def delete_by_source_type(source_type: str) -> int:
        """
        Delete all documents of a given source_type.

        Args:
            source_type: e.g. "github", "twitter"

        Returns:
            Number of rows deleted
        """
        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM intelligence_documents WHERE source_type = %s",
                    (source_type,)
                )
            conn.commit()
            return cur.rowcount
        except Exception as e:
            conn.rollback()
            raise StorageError(f"Failed to delete docs: {e}") from e
        finally:
            release_db(conn)

    @staticmethod
    def get_by_id(doc_id: str) -> Optional[dict]:
        """
        Get a document by its doc_id.

        Args:
            doc_id: The document ID

        Returns:
            Document dict or None if not found
        """
        conn = get_db()
        try:
            sql = """
            SELECT doc_id, source_id, source_type, source_url, raw_content, signal_score,
                   published_at, collected_at
            FROM intelligence_documents
            WHERE doc_id = %s
            """
            with conn.cursor() as cur:
                cur.execute(sql, (doc_id,))
                row = cur.fetchone()

            if row is None:
                return None

            return {
                "doc_id": row[0],
                "source_id": row[1],
                "source_type": row[2],
                "source_url": row[3],
                "raw_content": row[4],
                "signal_score": float(row[5]) if row[5] else 0.0,
                "published_at": row[6],
                "collected_at": row[7],
            }
        finally:
            release_db(conn)

    @staticmethod
    def exists(doc_id: str) -> bool:
        """
        Check if a document exists by doc_id.

        Args:
            doc_id: The document ID

        Returns:
            True if exists
        """
        conn = get_db()
        try:
            sql = "SELECT 1 FROM intelligence_documents WHERE doc_id = %s"
            with conn.cursor() as cur:
                cur.execute(sql, (doc_id,))
                return cur.fetchone() is not None
        finally:
            release_db(conn)

    @staticmethod
    def get_max_collected_at() -> Optional[datetime]:
        """
        Get the most recent collected_at timestamp.

        Returns:
            datetime or None if table is empty
        """
        conn = get_db()
        try:
            sql = "SELECT MAX(collected_at) FROM intelligence_documents"
            with conn.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
                return row[0] if row and row[0] else None
        finally:
            release_db(conn)

    @staticmethod
    def count() -> int:
        """Return total document count."""
        conn = get_db()
        try:
            sql = "SELECT COUNT(*) FROM intelligence_documents"
            with conn.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
                return row[0] if row else 0
        finally:
            release_db(conn)

    @staticmethod
    def get_by_source_type(source_type: str, limit: int = 1000) -> List[dict]:
        """
        Get documents by source type.

        Args:
            source_type: e.g., "arxiv", "twitter", "github"
            limit: Maximum number of documents to return

        Returns:
            List of document dicts
        """
        conn = get_db()
        try:
            sql = """
            SELECT doc_id, source_id, source_type, source_url, raw_content, signal_score,
                   published_at, collected_at
            FROM intelligence_documents
            WHERE source_type = %s
            ORDER BY collected_at DESC
            LIMIT %s
            """
            with conn.cursor() as cur:
                cur.execute(sql, (source_type, limit))
                rows = cur.fetchall()

            return [
                {
                    "doc_id": row[0],
                    "source_id": row[1],
                    "source_type": row[2],
                    "source_url": row[3],
                    "raw_content": row[4],
                    "signal_score": float(row[5]) if row[5] else 0.0,
                    "published_at": row[6],
                    "collected_at": row[7],
                }
                for row in rows
            ]
        finally:
            release_db(conn)

    @staticmethod
    def search(keyword: str, days: int = 14, limit: int = 10) -> List[dict]:
        """
        Full-text search raw documents (e.g. tweets) by keyword with time window.

        Args:
            keyword: ILIKE on raw_content
            days: Only documents collected within the last N days
            limit: Max rows

        Returns:
            List of dicts with doc_id, source_type, source_url, snippet (first 300 chars),
            signal_score, published_at, collected_at
        """
        conn = get_db()
        try:
            pattern = f"%{keyword}%"
            sql = """
            SELECT doc_id, source_id, source_type, source_url,
                   LEFT(raw_content, 300) AS snippet,
                   raw_content,
                   signal_score, published_at, collected_at
            FROM intelligence_documents
            WHERE raw_content ILIKE %s
              AND collected_at >= (NOW() - (%s::integer * INTERVAL '1 day'))
            ORDER BY signal_score DESC NULLS LAST, collected_at DESC
            LIMIT %s
            """
            with conn.cursor() as cur:
                cur.execute(sql, (pattern, days, limit))
                rows = cur.fetchall()

            out = []
            for row in rows:
                out.append({
                    "doc_id": row[0],
                    "source_id": row[1],
                    "source_type": row[2],
                    "source_url": row[3] or "",
                    "snippet": row[4] or "",
                    "raw_content": row[5] or "",
                    "signal_score": float(row[6]) if row[6] is not None else 0.0,
                    "published_at": row[7],
                    "collected_at": row[8],
                })
            return out
        finally:
            release_db(conn)
