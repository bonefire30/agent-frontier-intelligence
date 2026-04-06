"""
AFI Database Migrations
PostgreSQL schema setup for intelligence documents, entities, and claims
"""

CREATE_TABLES_SQL = """
-- Create tables if they don't exist (idempotent migration)
-- Use Alembic for future schema changes

-- Intelligence Documents table
CREATE TABLE IF NOT EXISTS intelligence_documents (
    doc_id VARCHAR(255) PRIMARY KEY,
    source_id VARCHAR(255) NOT NULL,
    source_type VARCHAR(50) NOT NULL CHECK (source_type IN ('twitter', 'github', 'arxiv')),
    source_url TEXT NOT NULL,
    published_at TIMESTAMP NOT NULL,
    collected_at TIMESTAMP NOT NULL,
    raw_content TEXT NOT NULL,
    entity_candidates TEXT[],  -- PostgreSQL array
    topic_candidates TEXT[],
    signal_score DECIMAL(3, 2) DEFAULT 0.0,
    is_verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Entities table
CREATE TABLE IF NOT EXISTS entities (
    entity_id VARCHAR(255) PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    aliases TEXT[],
    entity_type VARCHAR(50) NOT NULL CHECK (entity_type IN ('person', 'team', 'company', 'framework', 'protocol')),
    domain VARCHAR(255),
    github_handle VARCHAR(255),
    twitter_handle VARCHAR(255),
    first_seen TIMESTAMP NOT NULL,
    last_seen TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Claims table
CREATE TABLE IF NOT EXISTS claims (
    claim_id VARCHAR(255) PRIMARY KEY,
    doc_id VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    subject VARCHAR(255) NOT NULL,
    predicate VARCHAR(255),
    sentiment VARCHAR(20) DEFAULT 'neutral' CHECK (sentiment IN ('positive', 'neutral', 'negative')),
    novelty VARCHAR(20) DEFAULT 'established' CHECK (novelty IN ('new', 'evolving', 'established')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Claim-Evidence linking table (many-to-many)
CREATE TABLE IF NOT EXISTS claim_evidence (
    claim_id VARCHAR(255) NOT NULL REFERENCES claims(claim_id) ON DELETE CASCADE,
    doc_id VARCHAR(255) NOT NULL REFERENCES intelligence_documents(doc_id) ON DELETE CASCADE,
    linked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (claim_id, doc_id)
);

-- Indexes for common queries (idempotent - skip if already exists)

-- intelligence_documents indexes
CREATE INDEX IF NOT EXISTS idx_docs_source_type ON intelligence_documents(source_type);
CREATE INDEX IF NOT EXISTS idx_docs_published_at ON intelligence_documents(published_at DESC);
CREATE INDEX IF NOT EXISTS idx_docs_collected_at ON intelligence_documents(collected_at DESC);
CREATE INDEX IF NOT EXISTS idx_docs_source_id ON intelligence_documents(source_id);

-- entities indexes
CREATE INDEX IF NOT EXISTS idx_entities_name ON entities(name);
CREATE INDEX IF NOT EXISTS idx_entities_type ON entities(entity_type);
CREATE INDEX IF NOT EXISTS idx_entities_domain ON entities(domain);
CREATE INDEX IF NOT EXISTS idx_entities_last_seen ON entities(last_seen DESC);

-- claims indexes
CREATE INDEX IF NOT EXISTS idx_claims_subject ON claims(subject);
CREATE INDEX IF NOT EXISTS idx_claims_sentiment ON claims(sentiment);
CREATE INDEX IF NOT EXISTS idx_claims_novelty ON claims(novelty);
CREATE INDEX IF NOT EXISTS idx_claims_created_at ON claims(created_at DESC);

-- claim_evidence indexes
CREATE INDEX IF NOT EXISTS idx_evidence_claim_id ON claim_evidence(claim_id);
CREATE INDEX IF NOT EXISTS idx_evidence_doc_id ON claim_evidence(doc_id);
"""


def run_migrations(conn):
    """
    Execute the database migrations to create all tables.

    Args:
        conn: A psycopg2 database connection object
    """
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLES_SQL)
    conn.commit()
