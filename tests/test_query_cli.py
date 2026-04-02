"""Tests for QueryCLI."""

import json
import sys
from io import StringIO
from output.query_cli import QueryCLI


def test_builder_profile_query():
    cli = QueryCLI()
    result = cli.query_builder("Anthropic")
    assert "Anthropic" in result.get("name", "")
    assert "recent_activity" in result
    assert "domains" in result


def test_topic_dossier_query():
    cli = QueryCLI()
    result = cli.query_topic("agent")
    assert result["topic"] == "agent"
    assert "discussions" in result
    assert "key_entities" in result


def test_cli_usage_message():
    cli = QueryCLI()
    # When called with no args, should print usage
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        cli.run([])
        output = sys.stdout.getvalue()
    finally:
        sys.stdout = old_stdout
    assert "Usage" in output or "usage" in output.lower()


def test_cli_run_person_command():
    cli = QueryCLI()
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        cli.run(["--person", "Anthropic"])
        output = sys.stdout.getvalue()
    finally:
        sys.stdout = old_stdout
    result = json.loads(output)
    assert "Anthropic" in result.get("name", "")


def test_cli_run_topic_command():
    cli = QueryCLI()
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        cli.run(["--topic", "agent"])
        output = sys.stdout.getvalue()
    finally:
        sys.stdout = old_stdout
    result = json.loads(output)
    assert result["topic"] == "agent"


def test_cli_unknown_command():
    cli = QueryCLI()
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        cli.run(["--unknown"])
        output = sys.stdout.getvalue()
    finally:
        sys.stdout = old_stdout
    assert "Unknown" in output
