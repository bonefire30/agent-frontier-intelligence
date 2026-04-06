"""
AFI Storage - Claim Store
Persistence for LLM-extracted claims.
"""

import hashlib
from datetime import datetime
from typing import List, Optional

from storage.db import get_db, release_db, StorageError


def make_claim_id(doc_id: str, subject: str, content: str) -> str:
    """
    Generate a deterministic claim_id from doc_id + subject + content.

    Args:
        doc_id: Document ID this claim came from
        subject: Claim subject
        content: Claim content

    Returns:
        SHA256 hash string
    """
    raw = f"{doc_id}:{subject}:{content}"
    return hashlib.sha256(raw.encode()).hexdigest()


class ClaimStore:
    """Store and retrieve LLM-extracted claims."""

    @staticmethod
    def save(claim: dict) -> str:
        """
        Save a claim. Uses ON CONFLICT to upsert by claim_id.

        Args:
            claim: dict with keys:
                   doc_id, subject, predicate, content,
                   sentiment, novelty

        Returns:
            The claim_id

        Raises:
            StorageError: If save fails
        """
        conn = get_db()
        try:
            claim_id = claim.get("claim_id") or make_claim_id(
                claim["doc_id"],
                claim.get("subject", ""),
                claim.get("content", ""),
            )

            sql = """
            INSERT INTO claims
                (claim_id, doc_id, subject, predicate, content,
                 sentiment, novelty)
            VALUES
                (%(claim_id)s, %(doc_id)s, %(subject)s, %(predicate)s,
                 %(content)s, %(sentiment)s, %(novelty)s)
            ON CONFLICT (claim_id) DO UPDATE SET
                predicate = EXCLUDED.predicate,
                content = EXCLUDED.content,
                sentiment = EXCLUDED.sentiment,
                novelty = EXCLUDED.novelty
            """

            with conn.cursor() as cur:
                cur.execute(sql, {
                    "claim_id": claim_id,
                    "doc_id": claim.get("doc_id", ""),
                    "subject": claim.get("subject", ""),
                    "predicate": claim.get("predicate", ""),
                    "content": claim.get("content", ""),
                    "sentiment": claim.get("sentiment", "neutral"),
                    "novelty": claim.get("novelty", "established"),
                })
            conn.commit()
            return claim_id
        except Exception as e:
            conn.rollback()
            raise StorageError(f"Failed to save claim: {e}") from e
        finally:
            release_db(conn)

    @staticmethod
    def save_batch(claims: List[dict]) -> List[str]:
        """
        Save multiple claims efficiently.

        Args:
            claims: List of claim dicts

        Returns:
            List of claim_ids saved
        """
        claim_ids = []
        for claim in claims:
            claim_ids.append(ClaimStore.save(claim))
        return claim_ids

    @staticmethod
    def get_by_doc_id(doc_id: str) -> List[dict]:
        """
        Get all claims for a given document.

        Args:
            doc_id: The document ID

        Returns:
            List of claim dicts
        """
        conn = get_db()
        try:
            sql = """
            SELECT claim_id, doc_id, subject, predicate, content,
                   sentiment, novelty, created_at
            FROM claims
            WHERE doc_id = %s
            ORDER BY created_at DESC
            """
            with conn.cursor() as cur:
                cur.execute(sql, (doc_id,))
                rows = cur.fetchall()

            return [
                {
                    "claim_id": row[0],
                    "doc_id": row[1],
                    "subject": row[2],
                    "predicate": row[3],
                    "content": row[4],
                    "sentiment": row[5],
                    "novelty": row[6],
                    "created_at": row[7],
                }
                for row in rows
            ]
        finally:
            release_db(conn)

    @staticmethod
    def get_recent(limit: int = 100) -> List[dict]:
        """
        Get the most recent claims.

        Args:
            limit: Maximum number of claims to return

        Returns:
            List of claim dicts
        """
        conn = get_db()
        try:
            sql = """
            SELECT claim_id, doc_id, subject, predicate, content,
                   sentiment, novelty, created_at
            FROM claims
            ORDER BY created_at DESC
            LIMIT %s
            """
            with conn.cursor() as cur:
                cur.execute(sql, (limit,))
                rows = cur.fetchall()

            return [
                {
                    "claim_id": row[0],
                    "doc_id": row[1],
                    "subject": row[2],
                    "predicate": row[3],
                    "content": row[4],
                    "sentiment": row[5],
                    "novelty": row[6],
                    "created_at": row[7],
                }
                for row in rows
            ]
        finally:
            release_db(conn)

    @staticmethod
    def search(keyword: str, limit: int = 50) -> List[dict]:
        """
        Search claims by keyword in content or subject.

        Args:
            keyword: Search term
            limit: Maximum results

        Returns:
            List of matching claim dicts
        """
        conn = get_db()
        try:
            sql = """
            SELECT claim_id, doc_id, subject, predicate, content,
                   sentiment, novelty, created_at
            FROM claims
            WHERE content ILIKE %s OR subject ILIKE %s
            ORDER BY created_at DESC
            LIMIT %s
            """
            pattern = f"%{keyword}%"
            with conn.cursor() as cur:
                cur.execute(sql, (pattern, pattern, limit))
                rows = cur.fetchall()

            return [
                {
                    "claim_id": row[0],
                    "doc_id": row[1],
                    "subject": row[2],
                    "predicate": row[3],
                    "content": row[4],
                    "sentiment": row[5],
                    "novelty": row[6],
                    "created_at": row[7],
                }
                for row in rows
            ]
        finally:
            release_db(conn)

    @staticmethod
    def count() -> int:
        """Return total claim count."""
        conn = get_db()
        try:
            sql = "SELECT COUNT(*) FROM claims"
            with conn.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
                return row[0] if row else 0
        finally:
            release_db(conn)

    @staticmethod
    def delete_by_doc_id_prefix(prefix: str) -> int:
        """
        Delete all claims whose doc_id starts with the given prefix.
        Used to clean up claims from deleted/filtered sources.

        Args:
            prefix: e.g. "github-" to delete all GitHub-sourced claims

        Returns:
            Number of rows deleted
        """
        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM claims WHERE doc_id LIKE %s",
                    (f"{prefix}%",)
                )
            conn.commit()
            return cur.rowcount
        except Exception as e:
            conn.rollback()
            raise StorageError(f"Failed to delete claims: {e}") from e
        finally:
            release_db(conn)

    @staticmethod
    def delete_orphaned() -> int:
        """
        Delete all claims whose doc_id is no longer in intelligence_documents.
        This cleans up claims from deleted/filtered source docs.
        """
        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM claims
                    WHERE doc_id NOT IN (SELECT doc_id FROM intelligence_documents)
                """)
            conn.commit()
            return cur.rowcount
        except Exception as e:
            conn.rollback()
            raise StorageError(f"Failed to delete orphaned claims: {e}") from e
        finally:
            release_db(conn)
