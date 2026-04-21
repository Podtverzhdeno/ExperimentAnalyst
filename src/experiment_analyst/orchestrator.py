"""Orchestrator - LangGraph workflow for experiment analysis.

This module creates and manages the LangGraph state graph that orchestrates
all nodes (MetricsReader, Comparator, HumanReview, Explainer).
"""

from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, StateGraph

from experiment_analyst.nodes.comparator import comparator_node_with_error_handling
from experiment_analyst.nodes.explainer import explainer_node_with_error_handling
from experiment_analyst.nodes.human_review import human_review_node_with_error_handling
from experiment_analyst.nodes.metrics_reader import metrics_reader_node_with_error_handling


# ============================================
# State Definition
# ============================================


class AgentState(TypedDict, total=False):
    """State for the experiment analysis workflow.

    This state is passed between nodes and updated by each node.
    """

    # Input
    query: str  # User's question
    experiment_id: Optional[str]  # Optional experiment ID
    version_ids: Optional[List[str]]  # Optional specific version IDs
    source_name: Optional[str]  # Optional data source name

    # Intermediate data
    raw_data: Optional[Dict[str, Any]]  # Raw experiment data
    comparison: Optional[Dict[str, Any]]  # Comparison results
    human_feedback: Optional[str]  # Feedback from human review
    review_approved: Optional[bool]  # Whether review was approved

    # Output
    answer: str  # Final answer
    insights: List[str]  # Key insights
    recommendations: List[str]  # Recommendations

    # Metadata
    current_step: str  # Current step in workflow
    errors: List[str]  # Errors encountered


# ============================================
# Routing Logic
# ============================================


def route_after_metrics_reader(state: AgentState) -> str:
    """Determine next node after MetricsReader.

    Args:
        state: Current state.

    Returns:
        Next node name.
    """
    # Check if there was an error
    if state.get("current_step") == "metrics_reader_failed":
        return END

    # Check if we have data
    raw_data = state.get("raw_data")
    if not raw_data or not raw_data.get("versions"):
        return END

    # If only one version, skip comparison
    if len(raw_data.get("versions", [])) == 1:
        return "explainer"

    # Multiple versions - do comparison
    return "comparator"


def route_after_comparator(state: AgentState) -> str:
    """Determine next node after Comparator.

    Args:
        state: Current state.

    Returns:
        Next node name.
    """
    # Check if there was an error
    if state.get("current_step") == "comparator_failed":
        return "explainer"  # Try to explain anyway

    # Go to human review
    return "human_review"


def route_after_human_review(state: AgentState) -> str:
    """Determine next node after HumanReview.

    Args:
        state: Current state.

    Returns:
        Next node name.
    """
    # Always go to explainer after review
    return "explainer"


def route_after_explainer(state: AgentState) -> str:
    """Determine next node after Explainer.

    Args:
        state: Current state.

    Returns:
        Next node name (always END).
    """
    # Explainer is the final node
    return END


# ============================================
# Graph Construction
# ============================================


def create_graph() -> StateGraph:
    """Create the LangGraph workflow.

    Returns:
        Compiled StateGraph ready to execute.
    """
    # Create graph
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("metrics_reader", metrics_reader_node_with_error_handling)
    workflow.add_node("comparator", comparator_node_with_error_handling)
    workflow.add_node("human_review", human_review_node_with_error_handling)
    workflow.add_node("explainer", explainer_node_with_error_handling)

    # Set entry point
    workflow.set_entry_point("metrics_reader")

    # Add conditional edges
    workflow.add_conditional_edges(
        "metrics_reader",
        route_after_metrics_reader,
        {
            "comparator": "comparator",
            "explainer": "explainer",
            END: END,
        },
    )

    workflow.add_conditional_edges(
        "comparator",
        route_after_comparator,
        {
            "human_review": "human_review",
            "explainer": "explainer",
        },
    )

    workflow.add_conditional_edges(
        "human_review",
        route_after_human_review,
        {
            "explainer": "explainer",
        },
    )

    workflow.add_conditional_edges(
        "explainer",
        route_after_explainer,
        {
            END: END,
        },
    )

    # Compile graph
    return workflow.compile()


# ============================================
# Execution
# ============================================


def analyze_experiment(
    query: str,
    experiment_id: Optional[str] = None,
    version_ids: Optional[List[str]] = None,
    source_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Analyze experiment and answer query.

    This is the main entry point for experiment analysis.

    Args:
        query: User's question.
        experiment_id: Optional experiment ID.
        version_ids: Optional specific version IDs to compare.
        source_name: Optional data source name.

    Returns:
        Dictionary with:
            - answer: Final answer (markdown)
            - insights: List of insights
            - recommendations: List of recommendations
            - raw_data: Raw experiment data
            - comparison: Comparison results
            - errors: Any errors encountered

    Example:
        >>> result = analyze_experiment(
        ...     query="Which version is better?",
        ...     experiment_id="my-experiment"
        ... )
        >>> print(result["answer"])
    """
    # Create initial state
    initial_state: AgentState = {
        "query": query,
        "experiment_id": experiment_id,
        "version_ids": version_ids,
        "source_name": source_name,
        "insights": [],
        "recommendations": [],
        "errors": [],
        "current_step": "start",
        "answer": "",
    }

    # Create and run graph
    graph = create_graph()
    final_state = graph.invoke(initial_state)

    # Return results
    return {
        "answer": final_state.get("answer", ""),
        "insights": final_state.get("insights", []),
        "recommendations": final_state.get("recommendations", []),
        "raw_data": final_state.get("raw_data"),
        "comparison": final_state.get("comparison"),
        "errors": final_state.get("errors", []),
    }


def analyze_experiment_stream(
    query: str,
    experiment_id: Optional[str] = None,
    version_ids: Optional[List[str]] = None,
    source_name: Optional[str] = None,
):
    """Analyze experiment with streaming (yields intermediate states).

    Args:
        query: User's question.
        experiment_id: Optional experiment ID.
        version_ids: Optional specific version IDs.
        source_name: Optional data source name.

    Yields:
        State updates as the graph executes.

    Example:
        >>> for state in analyze_experiment_stream(query="Which is better?"):
        ...     print(f"Step: {state['current_step']}")
    """
    # Create initial state
    initial_state: AgentState = {
        "query": query,
        "experiment_id": experiment_id,
        "version_ids": version_ids,
        "source_name": source_name,
        "insights": [],
        "recommendations": [],
        "errors": [],
        "current_step": "start",
        "answer": "",
    }

    # Create and stream graph
    graph = create_graph()
    for state in graph.stream(initial_state):
        yield state
