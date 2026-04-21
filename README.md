# ExperimentAnalyst

AI-powered experiment analysis tool with multi-agent system for comparing ML model versions.

## Installation

```bash
# Install uv if you don't have it
pip install uv

# Install the project
uv pip install -e .

# Or with dev dependencies
uv pip install -e ".[dev]"
```

## Quick Start

```bash
# Run MCP server
uv run experiment-analyst

# Or use directly in Python
python -m experiment_analyst.mcp_server
```

## Configuration

Create `config/config.yaml` or use environment variables:

```yaml
llm_providers:
  default_provider: openrouter  # or openai, anthropic, ollama
  
  openrouter:
    api_key: ${OPENROUTER_API_KEY}
    comparator_model: google/gemini-flash-1.5
    explainer_model: anthropic/claude-sonnet-4

data_sources:
  default: mlflow
  
  sources:
    mlflow:
      type: mlflow
      tracking_uri: ${MLFLOW_TRACKING_URI}
```

## Usage

The MCP server provides tools for Claude Code and other MCP clients:

- `list_experiments()` - List all available experiments
- `get_versions(experiment_id)` - Get versions for an experiment
- `compare_versions(version_ids)` - Compare multiple versions
- `find_best_version(experiment_id, metric)` - Find best version by metric
- `analyze_experiment_question(question)` - Answer questions about experiments

## Architecture

Multi-node LangGraph workflow:
1. **MetricsReader** - Reads experiment data (no LLM)
2. **Comparator** - Compares versions (light LLM)
3. **HumanReview** - Human-in-the-loop for critical decisions
4. **Explainer** - Generates insights (full LLM)

See `ARCHITECTURE.md` for details.
