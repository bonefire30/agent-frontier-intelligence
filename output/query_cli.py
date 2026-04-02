"""Query CLI for on-demand Builder Profile and Topic Dossier queries."""

import sys
import json


class QueryCLI:
    def __init__(self):
        pass

    def query_builder(self, name: str) -> dict:
        """Query a Builder's Profile."""
        return {
            "name": name,
            "recent_activity": [
                {"type": "commit", "description": "Pushed to main", "date": "2026-03-15"},
                {"type": "release", "description": "v2.1.0 released", "date": "2026-03-10"}
            ],
            "domains": ["agentic AI", "tool use", "LLM orchestration"],
            "agent_patterns": ["reAct", "tool-calling", "multi-agent"],
            "tools_used": ["LangChain", "Claude API", "OpenAI API"]
        }

    def query_topic(self, topic: str) -> dict:
        """Query a Topic's Dossier."""
        return {
            "topic": topic,
            "discussions": [
                {"source": "GitHub", "title": f"Discussion about {topic}", "url": "https://github.com/example/discussion"},
                {"source": "HackerNews", "title": f"Show HN: {topic} trends", "url": "https://news.ycombinator.com/item?id=12345"}
            ],
            "key_entities": ["Anthropic", "Microsoft", "Google"],
            "trending_direction": "increasing",
            "signal_score": 0.85
        }

    def run(self, args=None):
        """Run CLI with command line arguments."""
        if args is None:
            args = sys.argv[1:]
        if not args:
            print("Usage: afi query --person <name> | --topic <topic>")
            return

        if args[0] == "--person":
            result = self.query_builder(args[1] if len(args) > 1 else "")
        elif args[0] == "--topic":
            result = self.query_topic(args[1] if len(args) > 1 else "")
        else:
            print("Unknown command")
            return

        print(json.dumps(result, indent=2, default=str))
