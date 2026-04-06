"""
AFI Pipeline Workflow

Note: The pipeline uses individual node functions from pipeline.nodes directly
(collect_node, normalize_node, extract_node, analyze_node,
 generate_insights_node, output_node). This module is kept as a
 reference for the intended LangGraph-based architecture but is not
 used in the current pipeline execution.
"""

from pipeline.state import AFIState


def create_workflow():
    """
    Create and compile the AFI pipeline workflow.

    The intended workflow consists of 6 stages:
    1. collect - Collects intelligence from Twitter and GitHub
    2. normalize - Deduplicates collected documents
    3. extract - Extracts claims from normalized documents
    4. analyze - Detects frontier topics
    5. generate_insights - Generates structured insights from frontier topics
    6. output - Generates weekly memo

    Returns:
        A workflow object (not currently used by run.py)
    """
    # NOTE: LangGraph implementation was removed during P0 cleanup.
    # The pipeline currently uses individual node functions directly.
    # This function is kept to avoid breaking any external references.
    return None


def run_pipeline(topic: str = "agent engineering") -> AFIState:
    """
    Run the complete AFI pipeline.

    Note: This function is not used by run.py.
    The actual pipeline execution uses individual node functions directly.

    Args:
        topic: The research topic/area to analyze

    Returns:
        Final AFI state after pipeline completion
    """
    raise NotImplementedError(
        "run_pipeline is not implemented. "
        "Use run.py commands (weekly, collect, extract, etc.) instead."
    )
