"""
AFI Pipeline Workflow
LangGraph workflow definition for the AFI pipeline
"""

from langgraph.graph import StateGraph, END
from pipeline.state import AFIState
from pipeline.nodes import (collect_node, normalize_node, extract_node,
                            analyze_node, generate_insights_node, output_node)


def create_workflow():
    """
    Create and compile the AFI pipeline workflow.

    The workflow consists of 6 stages:
    1. collect - Collects intelligence from Twitter and GitHub
    2. normalize - Deduplicates collected documents
    3. extract - Extracts claims from normalized documents
    4. analyze - Detects frontier topics
    5. generate_insights - Generates structured insights from frontier topics
    6. output - Generates weekly memo

    Returns:
        Compiled LangGraph workflow
    """
    workflow = StateGraph(AFIState)

    # Add nodes
    workflow.add_node("collect", collect_node)
    workflow.add_node("normalize", normalize_node)
    workflow.add_node("extract", extract_node)
    workflow.add_node("analyze", analyze_node)
    workflow.add_node("generate_insights", generate_insights_node)
    workflow.add_node("output", output_node)

    # Set entry point
    workflow.set_entry_point("collect")

    # Add edges - linear pipeline
    workflow.add_edge("collect", "normalize")
    workflow.add_edge("normalize", "extract")
    workflow.add_edge("extract", "analyze")
    workflow.add_edge("analyze", "generate_insights")
    workflow.add_edge("generate_insights", "output")
    workflow.add_edge("output", END)

    return workflow.compile()


def run_pipeline(topic: str = "agent engineering") -> AFIState:
    """
    Run the complete AFI pipeline.

    Args:
        topic: The research topic/area to analyze

    Returns:
        Final AFI state after pipeline completion
    """
    import uuid

    # Initialize state
    initial_state: AFIState = {
        "topic": topic,
        "run_id": f"run-{uuid.uuid4().hex[:12]}",
        "status": "",
        "collected_docs": [],
        "normalized_docs": [],
        "extracted_claims": [],
        "frontier_topics": [],
        "weekly_memo": "",
        "error": "",
    }

    # Create and run workflow
    workflow = create_workflow()
    final_state = workflow.invoke(initial_state)

    return final_state
