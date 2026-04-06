"""
AFI Pipeline State Definition
Defines the shared state structure passed between pipeline nodes.
"""

from typing import TypedDict, List, Dict


class AFIState(TypedDict, total=False):
    """
    AFI Pipeline State

    Attributes:
        topic: The research topic/area being analyzed
        run_id: Unique identifier for this pipeline run
        status: Current status of the pipeline (empty, collected, normalized, extracted, analyzed, completed)
        collected_docs: Raw documents collected (doc dicts) or file paths (decoupled mode)
        raw_tweet_files: List of saved raw tweet file paths (decoupled collect mode)
        state_file: Path to state file written by collect (decoupled mode)
        normalized_docs: Deduplicated documents
        extracted_claims: Claims extracted from normalized documents
        frontier_topics: Emerging frontier topics detected from documents
        weekly_memo: Generated weekly memo string
        error: Error message if any stage failed
    """
    topic: str
    run_id: str
    status: str
    collected_docs: List[Dict]
    raw_tweet_files: List[str]
    state_file: str
    normalized_docs: List[Dict]
    extracted_claims: List[Dict]
    frontier_topics: List[Dict]
    weekly_memo: str
    error: str
