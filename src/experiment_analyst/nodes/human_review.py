"""Human Review Node - implements human-in-the-loop for critical decisions.

This node requests user confirmation before proceeding with final analysis,
based on configured thresholds and mode.
"""

from typing import Any, Dict, Optional

from experiment_analyst.utils.config import get_config


def human_review_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Request human review if needed.

    This node:
    1. Checks if review is needed based on config and thresholds
    2. If needed, requests user input
    3. Adds human feedback to state

    Args:
        state: Current graph state with:
            - raw_data: Raw experiment data
            - comparison: Comparison results

    Returns:
        Updated state with:
            - human_feedback: User's feedback (if provided)
            - review_approved: Boolean indicating if approved
            - current_step: "human_review"
    """
    config = get_config()
    review_config = config.human_review

    # Check if review is needed
    needs_review = _check_if_review_needed(state, review_config)

    if not needs_review:
        # Auto-approve
        return {
            **state,
            "human_feedback": "",
            "review_approved": True,
            "current_step": "human_review_auto_approved",
        }

    # Request review from user
    review_request = _build_review_request(state)

    # In a real implementation, this would:
    # 1. Send notification (terminal, Slack, etc.)
    # 2. Wait for user response (with timeout)
    # 3. Parse user response
    #
    # For now, we'll auto-approve with a note
    # TODO: Implement actual user interaction

    human_feedback = _get_user_feedback(review_request, review_config)

    return {
        **state,
        "human_feedback": human_feedback,
        "review_approved": True,
        "current_step": "human_review",
    }


def _check_if_review_needed(state: Dict[str, Any], review_config) -> bool:
    """Check if human review is needed based on config and thresholds.

    Args:
        state: Current state.
        review_config: Human review configuration.

    Returns:
        True if review is needed.
    """
    mode = review_config.mode

    # Always review mode
    if mode == "always_review":
        return True

    # Auto approve mode
    if mode == "auto_approve":
        return False

    # Review on threshold mode
    if mode == "review_on_threshold":
        return _check_thresholds(state, review_config.thresholds)

    # Default: no review
    return False


def _check_thresholds(state: Dict[str, Any], thresholds) -> bool:
    """Check if any threshold is triggered.

    Args:
        state: Current state.
        thresholds: Threshold configuration.

    Returns:
        True if any threshold is triggered.
    """
    comparison = state.get("comparison", {})
    if not comparison:
        return False

    metric_deltas = comparison.get("metric_deltas", {})

    # Check metric difference threshold
    if thresholds.metric_difference_percent:
        for metric, delta_info in metric_deltas.items():
            percent = abs(delta_info.get("percent", 0))
            if percent < thresholds.metric_difference_percent:
                # Difference is too small - needs review
                return True

    # Check conflicting metrics
    if thresholds.conflicting_metrics:
        improving = sum(1 for d in metric_deltas.values() if d.get("delta", 0) > 0)
        degrading = sum(1 for d in metric_deltas.values() if d.get("delta", 0) < 0)

        if improving > 0 and degrading > 0:
            # Some metrics improved, some degraded - needs review
            return True

    return False


def _build_review_request(state: Dict[str, Any]) -> Dict[str, Any]:
    """Build review request for user.

    Args:
        state: Current state.

    Returns:
        Review request dictionary.
    """
    comparison = state.get("comparison", {})
    raw_data = state.get("raw_data", {})

    # Build summary
    winner = comparison.get("winner", "unknown")
    summary = comparison.get("summary", "")
    metric_deltas = comparison.get("metric_deltas", {})

    # Format metric changes
    metric_changes = []
    for metric, delta_info in metric_deltas.items():
        delta = delta_info.get("delta", 0)
        percent = delta_info.get("percent", 0)
        trend = "↑" if delta > 0 else "↓"
        metric_changes.append(f"{metric}: {trend} {abs(percent):.2f}%")

    return {
        "summary": summary,
        "winner": winner,
        "metric_changes": metric_changes,
        "question": "The results are ambiguous. Please confirm which version to recommend.",
        "data": {
            "comparison": comparison,
            "versions": raw_data.get("versions", []),
        },
    }


def _get_user_feedback(
    review_request: Dict[str, Any],
    review_config,
) -> str:
    """Get feedback from user.

    In a real implementation, this would:
    1. Display review request to user (terminal, Slack, web UI)
    2. Wait for response (with timeout)
    3. Parse and return feedback

    For now, returns a placeholder.

    Args:
        review_request: Review request data.
        review_config: Review configuration.

    Returns:
        User feedback string.
    """
    # TODO: Implement actual user interaction
    # This is a placeholder for the MVP

    # In production, this would:
    # - Send notification via configured channels
    # - Wait for user response (with timeout)
    # - Return user's feedback

    # For now, auto-approve with note
    return "Auto-approved (user interaction not yet implemented)"


def human_review_node_with_error_handling(state: Dict[str, Any]) -> Dict[str, Any]:
    """Human review with error handling.

    Wraps the main node to catch and report errors gracefully.
    """
    try:
        return human_review_node(state)
    except Exception as e:
        # Add error to state
        errors = state.get("errors", [])
        errors.append(f"HumanReview error: {str(e)}")

        # Auto-approve on error
        return {
            **state,
            "human_feedback": f"Auto-approved due to error: {str(e)}",
            "review_approved": True,
            "errors": errors,
            "current_step": "human_review_error",
        }
