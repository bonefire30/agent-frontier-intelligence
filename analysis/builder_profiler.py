"""
Builder Profiler Module
Tracks entity/builder activities and builds profiles from intelligence documents
Prioritizes releases as the most signal-rich data source
"""

import re
from typing import List, Dict, Set
from collections import defaultdict


# Known entity patterns to detect in raw_content
KNOWN_COMPANIES = {
    "Anthropic", "Microsoft", "Google", "Meta", "OpenAI", "Amazon", "Apple",
    "xAI", "Mistral", "Cohere", "Adobe", "Nvidia", "Intel", "AMD", "Salesforce",
    "IBM", "Palantir", "Scale AI", "Hugging Face", "DeepMind", "Meta AI"
}

KNOWN_FRAMEWORKS = {
    "LangChain", "LlamaIndex", "AutoGen", "CrewAI", "vertex-ai", "haystack",
    "griptide", "LangGraph", "Semantic Kernel", "PromptFlow", "Weaviate",
    "Chroma", "Qdrant", "Pinecone", "Milvus", "FAISS", "Llama.cpp", "vLLM",
    "Ollama", "GPT-4", "GPT-3.5", "Claude", "Gemini", "Llama"
}

# Activity keywords that indicate entity actions
ACTIVITY_PATTERNS = [
    "released", "launched", "announced", "deprecated", "updated",
    "added support", "built with", "created", "introduced", "acquired",
    "integrated", "open-sourced", "published", "unveiled", "launching"
]

# Agent-related patterns
AGENT_PATTERNS = [
    "tool-use", "tool use", "ReAct", "chain-of-thought", "multi-agent",
    "multi agent", "orchestration", "autonomous", "agentic", "reasoning",
    "planner", "executor", "agent system", "agent framework"
]


class BuilderProfiler:
    """Tracks entity activities and builds profiles from intelligence data."""

    def __init__(self, min_signal_score: float = 0.3):
        """
        Initialize the builder profiler.

        Args:
            min_signal_score: Minimum signal score to consider a document relevant
        """
        self.min_signal_score = min_signal_score

    def profile_builder(self, name: str, docs: List[Dict]) -> Dict:
        """
        Build a profile for a specific builder/entity.

        Args:
            name: Entity name to profile
            docs: List of intelligence documents (with raw_content, source_type, etc.)

        Returns:
            Profile dict with:
            - name: entity name
            - recent_activity: list of activity dicts {type, description, date, source}
            - domains: list of expertise areas
            - agent_patterns: list of agent patterns observed
            - tools_used: list of tools/frameworks used
            - activity_count: total activities found
        """
        if not docs:
            return {
                "name": name,
                "recent_activity": [],
                "domains": [],
                "agent_patterns": [],
                "tools_used": [],
                "activity_count": 0
            }

        name_lower = name.lower()
        recent_activity: List[Dict] = []
        domains: Set[str] = set()
        agent_patterns_found: Set[str] = set()
        tools_used: Set[str] = set()
        activity_count = 0

        for doc in docs:
            raw_content = doc.get("raw_content", "")
            if not raw_content:
                continue

            raw_lower = raw_content.lower()

            # Check if this document mentions the entity
            if name_lower not in raw_lower:
                continue

            signal_score = doc.get("signal_score", 0.5)
            if signal_score < self.min_signal_score:
                continue

            source_type = doc.get("source_type", "unknown")
            published_at = doc.get("published_at", "")
            source_url = doc.get("source_url", "")

            # Extract activity type and description
            activity_type = self._detect_activity_type(raw_content, name)
            if activity_type:
                activity_count += 1
                recent_activity.append({
                    "type": activity_type,
                    "description": raw_content[:200] + "..." if len(raw_content) > 200 else raw_content,
                    "date": published_at,
                    "source": source_url,
                    "source_type": source_type
                })

            # Detect agent patterns
            for pattern in AGENT_PATTERNS:
                if pattern.lower() in raw_lower:
                    agent_patterns_found.add(pattern)

            # Detect tools/frameworks mentioned with this entity
            for framework in KNOWN_FRAMEWORKS:
                if framework.lower() in raw_lower:
                    tools_used.add(framework)

            # Infer domains from content
            inferred_domains = self._infer_domains(raw_content)
            domains.update(inferred_domains)

        # Sort recent_activity by date (most recent first)
        recent_activity.sort(key=lambda x: x.get("date", ""), reverse=True)

        return {
            "name": name,
            "recent_activity": recent_activity[:20],  # Limit to 20 most recent
            "domains": sorted(list(domains)),
            "agent_patterns": sorted(list(agent_patterns_found)),
            "tools_used": sorted(list(tools_used)),
            "activity_count": activity_count
        }

    def extract_entities_from_docs(self, docs: List[Dict]) -> List[Dict]:
        """
        Extract entities from documents based on keywords and patterns.

        Scans raw_content for known entity names and patterns like:
        - Company names: Anthropic, Microsoft, Google, Meta, OpenAI, etc.
        - Framework names: LangChain, LlamaIndex, AutoGen, CrewAI, etc.
        - Patterns: "released", "launched", "announced", "deprecated"

        Returns:
            List of entity activity dicts {entity, activity, date, source, source_type}
        """
        entities: List[Dict] = []

        for doc in docs:
            raw_content = doc.get("raw_content", "")
            if not raw_content:
                continue

            raw_lower = raw_content.lower()
            source_type = doc.get("source_type", "")
            is_release = source_type == "github" and "/releases/" in doc.get("source_url", "")

            # Check for known companies
            for company in KNOWN_COMPANIES:
                if company.lower() in raw_lower:
                    activity = self._detect_activity_type(raw_content, company)
                    if not activity:
                        # For releases without detected activity, use "released" as default
                        activity = "released" if is_release else "mentioned"
                    entities.append({
                        "entity": company,
                        "activity": activity,
                        "date": doc.get("published_at", ""),
                        "source": doc.get("source_url", ""),
                        "source_type": source_type,
                        "signal_score": doc.get("signal_score", 0.5),
                        "is_release": is_release
                    })

            # Check for known frameworks
            for framework in KNOWN_FRAMEWORKS:
                if framework.lower() in raw_lower:
                    activity = self._detect_activity_type(raw_content, framework)
                    if not activity:
                        activity = "released" if is_release else "used"
                    entities.append({
                        "entity": framework,
                        "activity": activity,
                        "date": doc.get("published_at", ""),
                        "source": doc.get("source_url", ""),
                        "source_type": source_type,
                        "signal_score": doc.get("signal_score", 0.5),
                        "is_release": is_release
                    })

        return entities

    def get_builder_updates(self, docs: List[Dict], top_n: int = 10) -> List[Dict]:
        """
        Get key builder updates for the weekly memo.
        Prioritizes releases as the most signal-rich source.

        Args:
            docs: List of intelligence documents
            top_n: Maximum number of updates to return

        Returns:
            List of update dicts {entity, activity, date, significance}
        """
        if not docs:
            return []

        # Extract all entities from docs
        entities = self.extract_entities_from_docs(docs)

        if not entities:
            return []

        # Deduplicate and aggregate by entity
        # Priority: releases > other sources, higher signal_score wins
        entity_activities: Dict[str, Dict] = {}
        for entity_data in entities:
            entity = entity_data["entity"]
            signal_score = entity_data.get("signal_score", 0.5)
            is_release = entity_data.get("is_release", False)

            # Boost signal score for releases (they are more reliable)
            effective_score = signal_score * 1.2 if is_release else signal_score

            if entity not in entity_activities:
                entity_activities[entity] = {
                    "entity": entity,
                    "activity": entity_data["activity"],
                    "date": entity_data["date"],
                    "significance": effective_score,
                    "source": entity_data["source"],
                    "source_type": entity_data["source_type"],
                    "is_release": is_release
                }
            else:
                # Update if higher effective signal score
                if effective_score > entity_activities[entity]["significance"]:
                    entity_activities[entity]["significance"] = effective_score
                    entity_activities[entity]["activity"] = entity_data["activity"]
                    entity_activities[entity]["date"] = entity_data["date"]
                    entity_activities[entity]["is_release"] = is_release

        # Sort by significance and return top_n
        updates = list(entity_activities.values())
        updates.sort(key=lambda x: x.get("significance", 0), reverse=True)

        # Remove internal fields before returning
        for update in updates:
            update.pop("is_release", None)

        return updates[:top_n]

    def _detect_activity_type(self, content: str, entity: str) -> str:
        """
        Detect the type of activity mentioned for an entity.

        Args:
            content: Document raw content
            entity: Entity name to check

        Returns:
            Activity type string or empty string if not found
        """
        content_lower = content.lower()
        entity_lower = entity.lower()

        for pattern in ACTIVITY_PATTERNS:
            # Look for pattern near entity mention
            pattern_idx = content_lower.find(pattern)
            if pattern_idx != -1:
                # Check if entity is within 100 chars of the pattern
                start = max(0, pattern_idx - 100)
                end = min(len(content), pattern_idx + len(pattern) + 100)
                context = content_lower[start:end]
                if entity_lower in context:
                    return pattern

        return ""

    def _infer_domains(self, content: str) -> List[str]:
        """
        Infer domain expertise from content keywords.

        Args:
            content: Document raw content

        Returns:
            List of inferred domain strings
        """
        content_lower = content.lower()
        domains = []

        domain_keywords = {
            "RAG": ["rag", "retrieval", "retrieval-augmented"],
            "Code Generation": ["code generation", "coding", "programming", "swe-bench"],
            "Reasoning": ["reasoning", "chain-of-thought", "cot", "reasoner"],
            "Agent": ["agent", "agentic", "autonomous", "multi-agent"],
            "Vision": ["vision", "image", "multimodal", "visual"],
            "Audio": ["audio", "speech", "voice", "asr"],
            "Fine-tuning": ["fine-tune", "fine-tuning", "finetuning", "training", "lora"],
            "Embedding": ["embedding", "embeddings", "vector"],
            "Safety": ["safety", "rlhf", "constitutional ai", "alignment"],
            "Evaluation": ["benchmark", "evaluation", "评估", "evals"]
        }

        for domain, keywords in domain_keywords.items():
            for keyword in keywords:
                if keyword in content_lower:
                    domains.append(domain)
                    break

        return domains
