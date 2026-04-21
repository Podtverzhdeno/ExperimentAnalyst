"""Comparator Node - compares experiment versions using light LLM.

This node uses a lightweight LLM to analyze differences between versions
and produce structured comparison results.
"""

import json
from typing import Any, Dict

from experiment_analyst.llm_provider import get_llm
from experiment_analyst.utils.prompts import format_comparator_prompt


def comparator_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Compare versions using light LLM.

    This node:
    1. Takes raw_data from state
    2. Uses light LLM to analyze differences
    3. Returns structured comparison (JSON)

    Args:
        state: Current graph state with:
            - raw_data: Dictionary with versions data

    Returns:
        Updated state with:
            - comparison: Dictionary with comparison results
            - current_step: "comparator"
    """
    raw_data = state.get("raw_data")
    if not raw_data:
        raise ValueError("No raw_data in state")

    # Get light LLM for comparison
    llm = get_llm("comparator")

    # Format prompt
    prompt = format_comparator_prompt(raw_data)

    # Invoke LLM
    try:
        response = llm.invoke(prompt)
        response_text = response.content

        # Try to parse JSON response
        comparison = _parse_comparison_response(response_text)

    except Exception as e:
        # Fallback: basic comparison without LLM
        comparison = _basic_comparison(raw_data)
        comparison["llm_error"] = str(e)

    # Update state
    return {
        **state,
        "comparison": comparison,
        "current_step": "comparator",
    }


def _parse_comparison_response(response_text: str) -> Dict[str, Any]:
    """Parse LLM response into comparison dictionary.

    Args:
        response_text: LLM response (should be JSON).

    Returns:
        Parsed comparison dictionary.

    Raises:
        ValueError: If response is not valid JSON.
    """
    # Try to extract JSON from response
    # LLM might wrap JSON in markdown code blocks
    text = response_text.strip()

    # Remove markdown code blocks if present
    if text.startswith("```json"):
        text = text[7:]  # Remove ```json
    if text.startswith("```"):
        text = text[3:]  # Remove ```
    if text.endswith("```"):
        text = text[:-3]  # Remove ```

    text = text.strip()

    # Parse JSON
    try:
        comparison = json.loads(text)
        return comparison
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in LLM response: {e}")


def _basic_comparison(raw_data: Dict[str, Any]) -> Dict[str, Any]:
    """Create basic comparison without LLM (fallback).

    Args:
        raw_data: Raw experiment data.

    Returns:
        Basic comparison dictionary.
    """
    versions = raw_data.get("versions", [])

    if len(versions) < 2:
        return {
            "winner": versions[0]["version_id"] if versions else None,
            "metric_deltas": {},
            "param_differences": {},
            "summary": "Only one version available, no comparison possible.",
        }

    # Simple comparison: compare first two versions
    v1 = versions[0]
    v2 = versions[1]

    # Calculate metric deltas
    metric_deltas = {}
    all_metrics = set(v1["metrics"].keys()) | set(v2["metrics"].keys())

    for metric in all_metrics:
        val1 = v1["metrics"].get(metric, 0)
        val2 = v2["metrics"].get(metric, 0)

        delta = val2 - val1
        percent = (delta / val1 * 100) if val1 != 0 else 0

        metric_deltas[metric] = {
            "delta": delta,
            "percent": percent,
            "significance": "high" if abs(percent) > 5 else "low",
            "trend": "improving" if delta > 0 else "degrading",
        }

    # Find parameter differences
    param_differences = {}
    all_params = set(v1["params"].keys()) | set(v2["params"].keys())

    for param in all_params:
        val1 = v1["params"].get(param)
        val2 = v2["params"].get(param)

        if val1 != val2:
            param_differences[param] = {
                "v1": val1,
                "v2": val2,
                "impact": "unknown",
            }

    # Determine winner (simple heuristic: more improved metrics)
    improved_count = sum(1 for m in metric_deltas.values() if m["delta"] > 0)
    degraded_count = sum(1 for m in metric_deltas.values() if m["delta"] < 0)

    winner = v2["version_id"] if improved_count > degraded_count else v1["version_id"]

    return {
        "winner": winner,
        "metric_deltas": metric_deltas,
        "param_differences": param_differences,
        "key_insights": [],
        "summary": f"Basic comparison: {improved_count} metrics improved, {degraded_count} degraded",
    }


def comparator_node_with_error_handling(state: Dict[str, Any]) -> Dict[str, Any]:
    """Comparator with error handling.

    Wraps the main node to catch and report errors gracefully.
    """
    try:
        return comparator_node(state)
    except Exception as e:
        # Add error to state
        errors = state.get("errors", [])
        errors.append(f"Comparator error: {str(e)}")

        # Try basic comparison as fallback
        try:
            raw_data = state.get("raw_data", {})
            comparison = _basic_comparison(raw_data)
            comparison["error"] = str(e)

            return {
                **state,
                "comparison": comparison,
                "errors": errors,
                "current_step": "comparator_fallback",
            }
        except Exception:
            return {
                **state,
                "errors": errors,
                "current_step": "comparator_failed",
            }
