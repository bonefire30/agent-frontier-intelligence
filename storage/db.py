"""
AFI Storage - Database Connection Singleton
PostgreSQL connection pool management.
"""

import os
import sys
from typing import Optional

import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


class StorageError(Exception):
    """Raised when storage operations fail."""
    pass


_connection_pool: Optional[pool.ThreadedConnectionPool] = None


def _get_config() -> dict:
    """Load DB config from config module."""
    try:
        from config import DB_CONFIG
        return DB_CONFIG
    except ImportError:
        # Fallback defaults
        return {
            "host": os.getenv("DB_HOST", "localhost"),
            "port": int(os.getenv("DB_PORT", "5432")),
            "database": os.getenv("DB_NAME", "afi_intelligence"),
            "user": os.getenv("DB_USER", "postgres"),
            "password": os.getenv("AFI_DB_PASSWORD", "123456"),
        }


def init_db(min_connections: int = 1, max_connections: int = 5) -> pool.ThreadedConnectionPool:
    """
    Initialize the database connection pool.

    Args:
        min_connections: Minimum connections in pool
        max_connections: Maximum connections in pool

    Returns:
        ThreadedConnectionPool instance

    Raises:
        StorageError: If connection fails
    """
    global _connection_pool

    if _connection_pool is not None:
        return _connection_pool

    config = _get_config()

    try:
        _connection_pool = pool.ThreadedConnectionPool(
            min_connections,
            max_connections,
            host=config["host"],
            port=config["port"],
            database=config["database"],
            user=config["user"],
            password=config["password"],
        )
        return _connection_pool
    except psycopg2.OperationalError as e:
        raise StorageError(f"Failed to connect to database: {e}") from e


def get_db():
    """
    Get a connection from the pool.
    Creates the pool if it doesn't exist.

    Returns:
        psycopg2 connection object

    Raises:
        StorageError: If pool exhausted or not initialized
    """
    global _connection_pool

    if _connection_pool is None:
        init_db()

    try:
        conn = _connection_pool.getconn()
        return conn
    except psycopg2.OperationalError as e:
        raise StorageError(f"Failed to get connection from pool: {e}") from e


def release_db(conn):
    """
    Release a connection back to the pool.

    Args:
        conn: psycopg2 connection to release
    """
    if _connection_pool is not None:
        _connection_pool.putconn(conn)


def close_db():
    """
    Close all connections in the pool.
    """
    global _connection_pool

    if _connection_pool is not None:
        _connection_pool.closeall()
        _connection_pool = None


def reset_pool():
    """
    Reset the connection pool (close all connections).
    Call this in test fixtures to ensure clean state.
    """
    close_db()
