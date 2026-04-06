"""
AFI Pipeline Module
Decoupled pipeline nodes for Agent Frontier Intelligence.
The pipeline uses individual node functions directly (not LangGraph).
"""

from pipeline.state import AFIState
from pipeline.nodes import (
    collect_node,
    normalize_node,
    extract_node,
    analyze_node,
    output_node,
)
from pipeline.workflow import create_workflow, run_pipeline

__all__ = [
    "AFIState",
    "collect_node",
    "normalize_node",
    "extract_node",
    "analyze_node",
    "output_node",
    "create_workflow",
    "run_pipeline",
]
