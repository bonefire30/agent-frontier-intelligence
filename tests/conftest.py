"""
Pytest configuration and shared fixtures.
"""

import pytest


def _clean_storage():
    """Clean test data from storage tables and reset connection pool."""
    import psycopg2
    import os

    # Reset the connection pool first to close all existing connections
    try:
        from storage.db import reset_pool
        reset_pool()
    except Exception:
        pass

    try:
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.getenv("DB_NAME", "afi_intelligence"),
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("AFI_DB_PASSWORD", "123456"),
        )
        conn.autocommit = True
        cur = conn.cursor()

        # Clean ALL storage tables
        cur.execute("DELETE FROM claim_evidence")
        cur.execute("DELETE FROM claims")
        cur.execute("DELETE FROM documents")
        cur.execute("DELETE FROM weekly_topics")
        cur.execute("DELETE FROM weekly_memos")

        conn.close()
        return True
    except Exception:
        return False


@pytest.fixture(autouse=True)
def clean_test_data():
    """
    Clean up ALL storage tables and reset connection pool before each test.
    This ensures test isolation.
    """
    _clean_storage()
    yield
    # Also clean after to keep DB clean for next test
    _clean_storage()

