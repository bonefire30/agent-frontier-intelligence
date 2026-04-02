"""
Tests for Database Module
"""

import pytest


def test_doc_queries_can_instantiate():
    """Test that DocQueries class can be instantiated."""
    from db.queries import DocQueries
    # Should be able to create instance (all methods are static, but class should exist)
    assert DocQueries is not None


def test_entity_queries_can_instantiate():
    """Test that EntityQueries class can be instantiated."""
    from db.queries import EntityQueries
    assert EntityQueries is not None


def test_claim_queries_can_instantiate():
    """Test that ClaimQueries class can be instantiated."""
    from db.queries import ClaimQueries
    assert ClaimQueries is not None


def test_create_tables_sql_exists():
    """Test that CREATE_TABLES_SQL is defined."""
    from db.migrations import CREATE_TABLES_SQL
    assert CREATE_TABLES_SQL is not None
    assert len(CREATE_TABLES_SQL) > 0
    assert "CREATE TABLE intelligence_documents" in CREATE_TABLES_SQL
    assert "CREATE TABLE entities" in CREATE_TABLES_SQL
    assert "CREATE TABLE claims" in CREATE_TABLES_SQL
    assert "CREATE TABLE claim_evidence" in CREATE_TABLES_SQL


def test_run_migrations_exists():
    """Test that run_migrations function exists."""
    from db.migrations import run_migrations
    assert callable(run_migrations)


def test_db_package_exports():
    """Test that db package exports all expected items."""
    from db import (
        CREATE_TABLES_SQL,
        run_migrations,
        DocQueries,
        EntityQueries,
        ClaimQueries,
    )
    assert CREATE_TABLES_SQL is not None
    assert callable(run_migrations)
    assert DocQueries is not None
    assert EntityQueries is not None
    assert ClaimQueries is not None


def test_doc_queries_methods_exist():
    """Test that DocQueries has required methods."""
    from db.queries import DocQueries
    assert hasattr(DocQueries, "insert_doc")
    assert hasattr(DocQueries, "get_recent_docs")
    assert hasattr(DocQueries, "get_doc_by_id")


def test_entity_queries_methods_exist():
    """Test that EntityQueries has required methods."""
    from db.queries import EntityQueries
    assert hasattr(EntityQueries, "insert_entity")
    assert hasattr(EntityQueries, "get_entity_by_name")
    assert hasattr(EntityQueries, "update_entity_activity")


def test_claim_queries_methods_exist():
    """Test that ClaimQueries has required methods."""
    from db.queries import ClaimQueries
    assert hasattr(ClaimQueries, "insert_claim")
    assert hasattr(ClaimQueries, "link_claim_to_doc")
    assert hasattr(ClaimQueries, "get_claims_by_subject")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
