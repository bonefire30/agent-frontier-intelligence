"""
AFI Database Queries
Query helper classes for intelligence documents, entities, and claims
"""

from datetime import datetime


class DocQueries:
    """Query helpers for intelligence_documents table"""

    @staticmethod
    def insert_doc(conn, doc: dict) -> None:
        """
        Insert an intelligence document into the database.

        Args:
            conn: psycopg2 database connection
            doc: dict with keys matching intelligence_documents schema:
                 doc_id, source_id, source_type, source_url, published_at,
                 collected_at, raw_content, entity_candidates, topic_candidates,
                 signal_score, is_verified
        """
        sql = """
        INSERT INTO intelligence_documents
            (doc_id, source_id, source_type, source_url, published_at,
             collected_at, raw_content, entity_candidates, topic_candidates,
             signal_score, is_verified)
        VALUES
            (%(doc_id)s, %(source_id)s, %(source_type)s, %(source_url)s,
             %(published_at)s, %(collected_at)s, %(raw_content)s,
             %(entity_candidates)s, %(topic_candidates)s,
             %(signal_score)s, %(is_verified)s)
        ON CONFLICT (doc_id) DO UPDATE SET
            raw_content = EXCLUDED.raw_content,
            signal_score = EXCLUDED.signal_score,
            is_verified = EXCLUDED.is_verified
        """
        with conn.cursor() as cur:
            cur.execute(sql, {
                "doc_id": doc["doc_id"],
                "source_id": doc["source_id"],
                "source_type": doc["source_type"],
                "source_url": doc["source_url"],
                "published_at": doc["published_at"],
                "collected_at": doc["collected_at"],
                "raw_content": doc["raw_content"],
                "entity_candidates": doc.get("entity_candidates", []),
                "topic_candidates": doc.get("topic_candidates", []),
                "signal_score": doc.get("signal_score", 0.0),
                "is_verified": doc.get("is_verified", False),
            })
        conn.commit()

    @staticmethod
    def get_recent_docs(conn, days: int = 7, source_type: str = None) -> list:
        """
        Get recent intelligence documents.

        Args:
            conn: psycopg2 database connection
            days: number of days to look back (default 7)
            source_type: optional filter by 'twitter' or 'github'

        Returns:
            List of document dictionaries
        """
        sql = """
        SELECT doc_id, source_id, source_type, source_url, published_at,
               collected_at, raw_content, entity_candidates, topic_candidates,
               signal_score, is_verified
        FROM intelligence_documents
        WHERE collected_at >= CURRENT_TIMESTAMP - INTERVAL '%s days'
        """ % days

        params = []
        if source_type:
            sql += " AND source_type = %s"
            params.append(source_type)

        sql += " ORDER BY collected_at DESC"

        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

        return [
            {
                "doc_id": row[0],
                "source_id": row[1],
                "source_type": row[2],
                "source_url": row[3],
                "published_at": row[4],
                "collected_at": row[5],
                "raw_content": row[6],
                "entity_candidates": row[7] or [],
                "topic_candidates": row[8] or [],
                "signal_score": float(row[9]) if row[9] else 0.0,
                "is_verified": row[10],
            }
            for row in rows
        ]

    @staticmethod
    def get_doc_by_id(conn, doc_id: str) -> dict:
        """
        Get a single document by its ID.

        Args:
            conn: psycopg2 database connection
            doc_id: the document ID

        Returns:
            Document dictionary or None if not found
        """
        sql = """
        SELECT doc_id, source_id, source_type, source_url, published_at,
               collected_at, raw_content, entity_candidates, topic_candidates,
               signal_score, is_verified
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
            "published_at": row[4],
            "collected_at": row[5],
            "raw_content": row[6],
            "entity_candidates": row[7] or [],
            "topic_candidates": row[8] or [],
            "signal_score": float(row[9]) if row[9] else 0.0,
            "is_verified": row[10],
        }


class EntityQueries:
    """Query helpers for entities table"""

    @staticmethod
    def insert_entity(conn, entity: dict) -> None:
        """
        Insert or update an entity.

        Args:
            conn: psycopg2 database connection
            entity: dict with keys matching entities schema:
                    entity_id, name, aliases, entity_type, domain,
                    github_handle, twitter_handle, first_seen, last_seen
        """
        sql = """
        INSERT INTO entities
            (entity_id, name, aliases, entity_type, domain,
             github_handle, twitter_handle, first_seen, last_seen)
        VALUES
            (%(entity_id)s, %(name)s, %(aliases)s, %(entity_type)s,
             %(domain)s, %(github_handle)s, %(twitter_handle)s,
             %(first_seen)s, %(last_seen)s)
        ON CONFLICT (entity_id) DO UPDATE SET
            aliases = EXCLUDED.aliases,
            domain = EXCLUDED.domain,
            github_handle = EXCLUDED.github_handle,
            twitter_handle = EXCLUDED.twitter_handle,
            last_seen = EXCLUDED.last_seen,
            updated_at = CURRENT_TIMESTAMP
        """
        with conn.cursor() as cur:
            cur.execute(sql, {
                "entity_id": entity["entity_id"],
                "name": entity["name"],
                "aliases": entity.get("aliases", []),
                "entity_type": entity["entity_type"],
                "domain": entity.get("domain"),
                "github_handle": entity.get("github_handle"),
                "twitter_handle": entity.get("twitter_handle"),
                "first_seen": entity["first_seen"],
                "last_seen": entity["last_seen"],
            })
        conn.commit()

    @staticmethod
    def get_entity_by_name(conn, name: str) -> dict:
        """
        Get an entity by its name.

        Args:
            conn: psycopg2 database connection
            name: the entity name

        Returns:
            Entity dictionary or None if not found
        """
        sql = """
        SELECT entity_id, name, aliases, entity_type, domain,
               github_handle, twitter_handle, first_seen, last_seen,
               created_at, updated_at
        FROM entities
        WHERE name = %s
        """
        with conn.cursor() as cur:
            cur.execute(sql, (name,))
            row = cur.fetchone()

        if row is None:
            return None

        return {
            "entity_id": row[0],
            "name": row[1],
            "aliases": row[2] or [],
            "entity_type": row[3],
            "domain": row[4],
            "github_handle": row[5],
            "twitter_handle": row[6],
            "first_seen": row[7],
            "last_seen": row[8],
            "created_at": row[9],
            "updated_at": row[10],
        }

    @staticmethod
    def update_entity_activity(conn, name: str, activity: dict) -> None:
        """
        Update an entity's recent activity.

        Args:
            conn: psycopg2 database connection
            name: the entity name
            activity: dict with optional keys like twitter_activity, github_activity,
                      last_tweet_at, etc.
        """
        sql = """
        UPDATE entities
        SET last_seen = %s, updated_at = CURRENT_TIMESTAMP
        WHERE name = %s
        """
        with conn.cursor() as cur:
            cur.execute(sql, (activity.get("last_seen", datetime.now()), name))
        conn.commit()


class ClaimQueries:
    """Query helpers for claims and claim_evidence tables"""

    @staticmethod
    def insert_claim(conn, claim: dict) -> None:
        """
        Insert a claim into the database.

        Args:
            conn: psycopg2 database connection
            claim: dict with keys matching claims schema:
                   claim_id, content, subject, predicate, sentiment, novelty
        """
        sql = """
        INSERT INTO claims
            (claim_id, content, subject, predicate, sentiment, novelty)
        VALUES
            (%(claim_id)s, %(content)s, %(subject)s,
             %(predicate)s, %(sentiment)s, %(novelty)s)
        ON CONFLICT (claim_id) DO UPDATE SET
            content = EXCLUDED.content,
            predicate = EXCLUDED.predicate,
            sentiment = EXCLUDED.sentiment,
            novelty = EXCLUDED.novelty
        """
        with conn.cursor() as cur:
            cur.execute(sql, {
                "claim_id": claim["claim_id"],
                "content": claim["content"],
                "subject": claim["subject"],
                "predicate": claim.get("predicate"),
                "sentiment": claim.get("sentiment", "neutral"),
                "novelty": claim.get("novelty", "established"),
            })
        conn.commit()

    @staticmethod
    def link_claim_to_doc(conn, claim_id: str, doc_id: str) -> None:
        """
        Create a link between a claim and a source document.

        Args:
            conn: psycopg2 database connection
            claim_id: the claim ID
            doc_id: the document ID
        """
        sql = """
        INSERT INTO claim_evidence (claim_id, doc_id)
        VALUES (%s, %s)
        ON CONFLICT DO NOTHING
        """
        with conn.cursor() as cur:
            cur.execute(sql, (claim_id, doc_id))
        conn.commit()

    @staticmethod
    def get_claims_by_subject(conn, subject: str) -> list:
        """
        Get all claims for a given subject.

        Args:
            conn: psycopg2 database connection
            subject: the subject/entity name to search for

        Returns:
            List of claim dictionaries with evidence doc_ids
        """
        sql = """
        SELECT c.claim_id, c.content, c.subject, c.predicate,
               c.sentiment, c.novelty, c.created_at,
               array_agg(ce.doc_id) as evidence_docs
        FROM claims c
        LEFT JOIN claim_evidence ce ON c.claim_id = ce.claim_id
        WHERE c.subject = %s
        GROUP BY c.claim_id
        ORDER BY c.created_at DESC
        """
        with conn.cursor() as cur:
            cur.execute(sql, (subject,))
            rows = cur.fetchall()

        return [
            {
                "claim_id": row[0],
                "content": row[1],
                "subject": row[2],
                "predicate": row[3],
                "sentiment": row[4],
                "novelty": row[5],
                "created_at": row[6],
                "evidence_docs": [d for d in (row[7] or []) if d],
            }
            for row in rows
        ]
