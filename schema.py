"""
AFI Schema Definitions
TypedDict schemas for intelligence documents, claims, and entities
"""

from typing import TypedDict, List, Optional
from datetime import datetime


class Claim(TypedDict):
    """A claim or assertion extracted from a source"""
    claim_id: str
    content: str
    subject: str
    predicate: str
    evidence_links: List[str]
    sentiment: str  # "positive" | "neutral" | "negative"
    novelty: str   # "new" | "evolving" | "established"


class IntelligenceDocument(TypedDict):
    """A collected intelligence document from Twitter or GitHub"""
    doc_id: str
    source_id: str
    source_type: str  # "twitter" | "github"
    source_url: str
    published_at: datetime
    collected_at: datetime
    raw_content: str
    entity_candidates: List[str]
    topic_candidates: List[str]
    extracted_claims: List[Claim]  # Forward reference resolved
    signal_score: float
    is_verified: bool


class Entity(TypedDict):
    """An entity (person, team, company, framework) found in intelligence"""
    entity_id: str
    name: str
    aliases: List[str]
    entity_type: str  # "person" | "team" | "company" | "framework" | "protocol"
    domain: str
    github_handle: Optional[str]
    twitter_handle: Optional[str]
    first_seen: datetime
    last_seen: datetime


# Valid values for enum-like fields
SOURCE_TYPES = ["twitter", "github"]
SENTIMENT_VALUES = ["positive", "neutral", "negative"]
NOVELTY_VALUES = ["new", "evolving", "established"]
ENTITY_TYPES = ["person", "team", "company", "framework", "protocol"]
