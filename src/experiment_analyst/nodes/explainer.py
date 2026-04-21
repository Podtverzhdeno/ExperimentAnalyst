"""Explainer Node - generates insights and explanations using full LLM.

This node uses a powerful LLM to provide deep analysis, explanations,
and recommendations based on experiment data.
"""

from typing import Any, Dict

from experiment_analyst.llm_provider import get_llm
from experiment_analyst.utils.prompts import (
    format_explainer_prompt,
    format_explainer_prompt_short,
)


def explainer_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Generate explanations and insights using full LLM.

    This node:
    1. Takes raw_data, comparison, and query from state
    2. Uses full LLM to generate comprehensive analysis
    3. Returns answer with insights and recommendations

    Args:
        state: Current graph state with:
            - query: User's question
            - raw_data: Raw experiment data
            - comparison: Comparison results (optional)
            - human_feedback: Feedback from human review (optional)

    Returns:
        Updated state with:
            - answer: Generated explanation (markdown)
            - insights: List of key insights
            - recommendations: List of recommendations
            - current_step: "explainer"
    """
    query = state.get("query", "")
    raw_data = state.get("raw_data", {})
    comparison = state.get("comparison", {})
    human_feedback = state.get("human_feedback", "")

    if not raw_data:
        raise ValueError("No raw_data in state")

    # Get full LLM for explanation
    llm = get_llm("explainer")

    # Determine if we need full or short explanation
    use_short = _should_use_short_prompt(query, comparison)

    # Format prompt
    if use_short:
        prompt = format_explainer_prompt_short(query, raw_data)
    else:
        prompt = format_explainer_prompt(
            query=query,
            raw_data=raw_data,
            comparison=comparison,
            human_feedback=human_feedback,
        )

    # Invoke LLM
    try:
        response = llm.invoke(prompt)
        answer = response.content

        # Extract insights and recommendations from answer
        insights, recommendations = _extract_insights_and_recommendations(answer)

    except Exception as e:
        # Fallback: basic answer
        answer = _generate_fallback_answer(query, raw_data, comparison)
        insights = []
        recommendations = []
        answer += f"\n\n*Note: LLM error occurred: {str(e)}*"

    # Update state
    return {
        **state,
        "answer": answer,
        "insights": insights,
        "recommendations": recommendations,
        "current_step": "explainer",
    }


def _should_use_short_prompt(query: str, comparison: Dict[str, Any]) -> bool:
    """Determine if we should use short prompt.

    Use short prompt for simple queries that don't need deep analysis.

    Args:
        query: User's question.
        comparison: Comparison results.

    Returns:
        True if short prompt should be used.
    """
    # Simple heuristics
    simple_keywords = ["what", "which", "list", "show", "get"]
    query_lower = query.lower()

    # If query is very short and starts with simple keyword
    if len(query.split()) < 5 and any(query_lower.startswith(kw) for kw in simple_keywords):
        return True

    # If no comparison available, use short
    if not comparison:
        return True

    return False


def _extract_insights_and_recommendations(answer: str) -> tuple[list[str], list[str]]:
    """Extract insights and recommendations from markdown answer.

    Looks for sections like:
    - ## What happened
    - ## Recommendations

    Args:
        answer: Markdown answer from LLM.

    Returns:
        Tuple of (insights, recommendations).
    """
    insights = []
    recommendations = []

    lines = answer.split("\n")
    current_section = None

    for line in lines:
        line_stripped = line.strip()

        # Detect sections
        if "what happened" in line_stripped.lower() or "facts" in line_stripped.lower():
            current_section = "insights"
        elif "recommendation" in line_stripped.lower() or "what to do" in line_stripped.lower():
            current_section = "recommendations"
        elif line_stripped.startswith("##"):
            current_section = None

        # Extract bullet points
        if line_stripped.startswith("-") or line_stripped.startswith("*"):
            content = line_stripped[1:].strip()
            if current_section == "insights":
                insights.append(content)
            elif current_section == "recommendations":
                recommendations.append(content)

    return insights, recommendations


def _generate_fallback_answer(
    query: str,
    raw_data: Dict[str, Any],
    comparison: Dict[str, Any],
) -> str:
    """Generate basic answer without LLM (fallback).

    Args:
        query: User's question.
        raw_data: Raw experiment data.
        comparison: Comparison results.

    Returns:
        Basic markdown answer.
    """
    versions = raw_data.get("versions", [])

    if not versions:
        return "No experiment data available."

    # Build basic answer
    answer_parts = [
        f"# Analysis Results\n",
        f"Found {len(versions)} version(s).\n",
    ]

    # Add comparison summary if available
    if comparison:
        winner = comparison.get("winner")
        summary = comparison.get("summary", "")

        if winner:
            answer_parts.append(f"\n## Best Version\n")
            answer_parts.append(f"**{winner}** appears to be the best version.\n")

        if summary:
            answer_parts.append(f"\n## Summary\n")
            answer_parts.append(f"{summary}\n")

    # Add version details
    answer_parts.append(f"\n## Versions\n")
    for v in versions[:3]:  # Show top 3
        answer_parts.append(f"\n### {v['version_id']}\n")
        answer_parts.append(f"**Metrics:**\n")
        for metric, value in v["metrics"].items():
            answer_parts.append(f"- {metric}: {value}\n")

    return "".join(answer_parts)


def explainer_node_with_error_handling(state: Dict[str, Any]) -> Dict[str, Any]:
    """Explainer with error handling.

    Wraps the main node to catch and report errors gracefully.
    """
    try:
        return explainer_node(state)
    except Exception as e:
        # Add error to state
        errors = state.get("errors", [])
        errors.append(f"Explainer error: {str(e)}")

        # Try fallback answer
        try:
            query = state.get("query", "")
            raw_data = state.get("raw_data", {})
            comparison = state.get("comparison", {})

            answer = _generate_fallback_answer(query, raw_data, comparison)
            answer += f"\n\n*Note: Error occurred: {str(e)}*"

            return {
                **state,
                "answer": answer,
                "insights": [],
                "recommendations": [],
                "errors": errors,
                "current_step": "explainer_fallback",
            }
        except Exception:
            return {
                **state,
                "answer": "Failed to generate explanation.",
                "errors": errors,
                "current_step": "explainer_failed",
            }
