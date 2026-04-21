"""MCP Server for ExperimentAnalyst.

This module implements the Model Context Protocol (MCP) server,
providing tools, resources, and prompts for experiment analysis.
"""

from typing import Any, Dict, List, Optional

from fastmcp import FastMCP

from experiment_analyst.adapters import AdapterRegistry
from experiment_analyst.orchestrator import analyze_experiment
from experiment_analyst.utils.config import get_config


# Create MCP server
mcp = FastMCP("experiment-analyst")


# ============================================
# Tools
# ============================================


@mcp.tool()
def list_experiments(source_name: Optional[str] = None) -> List[Dict[str, Any]]:
    """List all available experiments.

    Args:
        source_name: Optional data source name. If not provided, uses default.

    Returns:
        List of experiments with id, name, and description.
    """
    config = get_config()

    # Get data source
    if not source_name:
        source_name = config.data_sources.get_default_source()

    source_config = config.data_sources.sources[source_name]

    # Create adapter
    adapter = AdapterRegistry.get_adapter(source_config.type, source_config.dict())

    # List experiments
    experiments = adapter.list_experiments()

    return [
        {
            "experiment_id": exp.experiment_id,
            "name": exp.name,
            "description": exp.description,
            "tags": exp.tags,
        }
        for exp in experiments
    ]


@mcp.tool()
def get_versions(
    experiment_id: str,
    source_name: Optional[str] = None,
    limit: Optional[int] = 10,
) -> List[Dict[str, Any]]:
    """Get versions for an experiment.

    Args:
        experiment_id: ID of the experiment.
        source_name: Optional data source name.
        limit: Maximum number of versions to return.

    Returns:
        List of versions with metrics and params.
    """
    config = get_config()

    # Get data source
    if not source_name:
        source_name = config.data_sources.get_default_source()

    source_config = config.data_sources.sources[source_name]

    # Create adapter
    adapter = AdapterRegistry.get_adapter(source_config.type, source_config.dict())

    # Get versions
    versions = adapter.get_versions(experiment_id, limit=limit)

    return [
        {
            "version_id": v.version_id,
            "metrics": v.metrics,
            "params": v.params,
            "status": v.status,
            "metadata": v.metadata,
        }
        for v in versions
    ]


@mcp.tool()
def compare_versions(
    version_ids: List[str],
    experiment_id: Optional[str] = None,
    source_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Compare multiple versions.

    Args:
        version_ids: List of version IDs to compare.
        experiment_id: Optional experiment ID.
        source_name: Optional data source name.

    Returns:
        Comparison results with winner, deltas, and insights.
    """
    result = analyze_experiment(
        query=f"Compare versions: {', '.join(version_ids)}",
        experiment_id=experiment_id,
        version_ids=version_ids,
        source_name=source_name,
    )

    return {
        "comparison": result.get("comparison", {}),
        "answer": result.get("answer", ""),
        "insights": result.get("insights", []),
    }


@mcp.tool()
def find_best_version(
    experiment_id: str,
    metric: str,
    mode: str = "max",
    source_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Find the best version based on a metric.

    Args:
        experiment_id: ID of the experiment.
        metric: Metric name to optimize (e.g., "accuracy", "loss").
        mode: "max" to maximize or "min" to minimize.
        source_name: Optional data source name.

    Returns:
        Best version with explanation.
    """
    config = get_config()

    # Get data source
    if not source_name:
        source_name = config.data_sources.get_default_source()

    source_config = config.data_sources.sources[source_name]

    # Create adapter
    adapter = AdapterRegistry.get_adapter(source_config.type, source_config.dict())

    # Find best version
    best_version = adapter.get_best_version(experiment_id, metric, mode)

    if not best_version:
        return {"error": "No versions found"}

    # Analyze why it's best
    result = analyze_experiment(
        query=f"Why is {best_version.version_id} the best version for {metric}?",
        experiment_id=experiment_id,
        version_ids=[best_version.version_id],
        source_name=source_name,
    )

    return {
        "best_version": {
            "version_id": best_version.version_id,
            "metrics": best_version.metrics,
            "params": best_version.params,
        },
        "metric": metric,
        "value": best_version.metrics.get(metric),
        "explanation": result.get("answer", ""),
    }


@mcp.tool()
def analyze_experiment_question(
    question: str,
    experiment_id: Optional[str] = None,
    source_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Answer a question about experiments.

    Args:
        question: Question to answer (e.g., "Which version is better?").
        experiment_id: Optional experiment ID.
        source_name: Optional data source name.

    Returns:
        Answer with insights and recommendations.
    """
    result = analyze_experiment(
        query=question,
        experiment_id=experiment_id,
        source_name=source_name,
    )

    return {
        "answer": result.get("answer", ""),
        "insights": result.get("insights", []),
        "recommendations": result.get("recommendations", []),
    }


# ============================================
# Resources
# ============================================


@mcp.resource("experiments://")
def list_experiments_resource() -> str:
    """List all experiments as a resource."""
    experiments = list_experiments()

    lines = ["# Available Experiments\n"]
    for exp in experiments:
        lines.append(f"## {exp['name']} ({exp['experiment_id']})\n")
        if exp.get("description"):
            lines.append(f"{exp['description']}\n")
        lines.append("\n")

    return "".join(lines)


@mcp.resource("experiments://{experiment_id}/versions")
def list_versions_resource(experiment_id: str) -> str:
    """List versions for an experiment as a resource."""
    versions = get_versions(experiment_id, limit=20)

    lines = [f"# Versions for Experiment {experiment_id}\n\n"]
    for v in versions:
        lines.append(f"## {v['version_id']}\n")
        lines.append(f"**Status:** {v['status']}\n\n")
        lines.append(f"**Metrics:**\n")
        for metric, value in v["metrics"].items():
            lines.append(f"- {metric}: {value}\n")
        lines.append("\n")

    return "".join(lines)


# ============================================
# Prompts
# ============================================


@mcp.prompt()
def analyze_results_prompt() -> str:
    """Prompt template for analyzing experiment results."""
    return """Analyze experiment results and provide insights.

Use the experiment-analyst tools to:
1. List available experiments
2. Get versions for the experiment
3. Compare versions
4. Explain differences

Focus on finding the best performing version and understanding why it's better.
"""


@mcp.prompt()
def compare_models_prompt() -> str:
    """Prompt template for comparing models."""
    return """Compare two or more model versions.

Use the compare_versions tool with the provided version IDs.
Analyze:
- Metric differences
- Parameter changes
- Performance trade-offs
- Recommendations

Provide a clear comparison with specific numbers.
"""


@mcp.prompt()
def find_best_prompt() -> str:
    """Prompt template for finding the best model."""
    return """Find the best model version based on a specific metric.

Use the find_best_version tool with:
- Experiment ID
- Metric name (e.g., "accuracy", "f1", "loss")
- Optimization direction (maximize or minimize)

Explain why this version is best and what makes it stand out.
"""


# ============================================
# Main Entry Point
# ============================================


def main():
    """Run the MCP server."""
    # Run server with stdio transport
    mcp.run()


if __name__ == "__main__":
    main()
