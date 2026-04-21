"""Metrics Reader Node - reads experiment data from data sources.

This node does not use LLM - it simply reads data using adapters.
"""

from typing import Any, Dict

from experiment_analyst.adapters import AdapterRegistry
from experiment_analyst.utils.config import get_config


def metrics_reader_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Read metrics from data source.

    This node:
    1. Gets data source configuration
    2. Creates appropriate adapter
    3. Reads versions/experiments
    4. Adds raw data to state

    Args:
        state: Current graph state with:
            - query: User's question
            - experiment_id: Optional experiment ID
            - version_ids: Optional specific version IDs
            - source_type: Optional data source type
            - source_path: Optional data source path

    Returns:
        Updated state with:
            - raw_data: Dictionary with versions and metadata
            - current_step: "metrics_reader"
    """
    config = get_config()

    # Determine data source
    source_name = state.get("source_name")
    if not source_name:
        # Use default data source
        source_name = config.data_sources.get_default_source()

    # Get data source config
    if source_name not in config.data_sources.sources:
        raise ValueError(f"Data source '{source_name}' not configured")

    source_config = config.data_sources.sources[source_name]

    # Create adapter
    adapter = AdapterRegistry.get_adapter(
        source_config.type,
        source_config.dict(),
    )

    # Read data based on what's requested
    experiment_id = state.get("experiment_id")
    version_ids = state.get("version_ids")

    if version_ids:
        # Specific versions requested
        versions = []
        for vid in version_ids:
            version_details = adapter.get_version_details(vid)
            versions.append(version_details.version)
    elif experiment_id:
        # All versions from experiment
        versions = adapter.get_versions(experiment_id)
    else:
        # Try to get default experiment
        experiments = adapter.list_experiments()
        if not experiments:
            raise ValueError("No experiments found")

        # Use first experiment
        experiment_id = experiments[0].experiment_id
        versions = adapter.get_versions(experiment_id)

    # Build raw data
    raw_data = {
        "source_name": source_name,
        "source_type": source_config.type,
        "experiment_id": experiment_id,
        "versions": [
            {
                "version_id": v.version_id,
                "metrics": v.metrics,
                "params": v.params,
                "metadata": v.metadata,
                "status": v.status,
            }
            for v in versions
        ],
        "version_count": len(versions),
    }

    # Update state
    return {
        **state,
        "raw_data": raw_data,
        "current_step": "metrics_reader",
    }


def metrics_reader_node_with_error_handling(state: Dict[str, Any]) -> Dict[str, Any]:
    """Metrics reader with error handling.

    Wraps the main node to catch and report errors gracefully.
    """
    try:
        return metrics_reader_node(state)
    except Exception as e:
        # Add error to state
        errors = state.get("errors", [])
        errors.append(f"MetricsReader error: {str(e)}")

        return {
            **state,
            "errors": errors,
            "current_step": "metrics_reader_failed",
        }
