"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-04-02

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # documents: raw collected documents
    op.create_table(
        "documents",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("doc_id", sa.String(length=64), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("raw_content", sa.Text(), nullable=True),
        sa.Column("signal_score", sa.Float(), nullable=True),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("collected_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("doc_id"),
    )
    op.create_index("idx_docs_source_type", "documents", ["source_type"])
    op.create_index("idx_docs_collected_at", "documents", ["collected_at"])

    # claims: LLM-extracted claims
    op.create_table(
        "claims",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("claim_id", sa.String(length=64), nullable=False),
        sa.Column("doc_id", sa.String(length=64), nullable=True),
        sa.Column("subject", sa.String(length=255), nullable=True),
        sa.Column("predicate", sa.Text(), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("sentiment", sa.String(length=20), nullable=True),
        sa.Column("novelty", sa.String(length=20), nullable=True),
        sa.Column(
            "evidence_links",
            postgresql.JSONB(),
            server_default="[]",
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_id"),
    )
    op.create_index("idx_claims_subject", "claims", ["subject"])
    op.create_index("idx_claims_created_at", "claims", ["created_at"])

    # weekly_topics: frontier topics per week
    op.create_table(
        "weekly_topics",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("week_id", sa.String(length=20), nullable=False),
        sa.Column("topic", sa.String(length=255), nullable=True),
        sa.Column("signal_score", sa.Float(), nullable=True),
        sa.Column("claims_count", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("week_id", "topic", name="uq_weekly_topic"),
    )
    op.create_index("idx_topics_week_id", "weekly_topics", ["week_id"])

    # weekly_memos: generated weekly memos
    op.create_table(
        "weekly_memos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("week_id", sa.String(length=20), nullable=False),
        sa.Column("topic", sa.String(length=255), nullable=True),
        sa.Column("memo_content", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column(
            "topic_briefs",
            postgresql.JSONB(),
            server_default="[]",
            nullable=True,
        ),
        sa.Column(
            "deep_analysis",
            postgresql.JSONB(),
            server_default="[]",
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("week_id"),
    )


def downgrade() -> None:
    op.drop_table("weekly_memos")
    op.drop_table("weekly_topics")
    op.drop_table("claims")
    op.drop_table("documents")
