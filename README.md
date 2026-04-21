# ExperimentAnalyst

AI-powered experiment analysis tool with multi-agent system for comparing ML model versions.

## Installation

```bash
# Install uv if you don't have it
pip install uv

# Clone and install
git clone https://github.com/Podtverzhdeno/ExperimentAnalyst.git
cd ExperimentAnalyst
uv pip install -e .

# Or with dev dependencies
uv pip install -e ".[dev]"
```

## Quick Start

### CLI Mode (Interactive Agent)

```bash
# Interactive mode
experiment-analyst

# List all experiments
experiment-analyst list

# Analyze with natural language query
experiment-analyst analyze "Which version is better?"
experiment-analyst analyze "Compare v1 and v2"
```

### MCP Server Mode (for integrations)

```bash
# Run as MCP server for Claude Code or other MCP clients
experiment-analyst-mcp
```

## Configuration

Create `config/config.yaml` or use environment variables:

```yaml
llm:
  default_provider: openrouter  # or openai, anthropic, ollama
  
  providers:
    openrouter:
      api_key: ${OPENROUTER_API_KEY}
      models:
        light: google/gemini-flash-1.5
        full: anthropic/claude-3.5-sonnet

data_sources:
  default: local_experiments
  
  sources:
    local_experiments:
      type: filesystem
      path: ${DEFAULT_DATA_SOURCE_PATH:./experiments}
    
    mlflow_tracking:
      type: mlflow
      tracking_uri: ${MLFLOW_TRACKING_URI}
```

### Environment Variables

Create `.env` file:

```bash
# LLM Provider API Keys
OPENROUTER_API_KEY=your_key_here
OPENAI_API_KEY=your_key_here
ANTHROPIC_API_KEY=your_key_here

# Data Source Path
DEFAULT_DATA_SOURCE_PATH=./experiments

# MLflow (optional)
MLFLOW_TRACKING_URI=http://localhost:5000

# Logging
LOG_LEVEL=INFO
```

## Usage Examples

### Interactive Mode

```bash
$ experiment-analyst

ExperimentAnalyst - Interactive Mode
================================================================================

Commands:
  list                    - List all experiments
  analyze <query>         - Analyze with natural language query
  help                    - Show this help
  exit                    - Exit

> list

Found 3 experiments:

  • my-model (experiment_1)
    Comparing different hyperparameters
    Tags: classification, production

> analyze Which version has the best accuracy?

Analyzing: Which version has the best accuracy?

 metrics_reader...
 comparator...
 explainer...

================================================================================
Based on the analysis, version v2 has the best accuracy at 94.5%...
================================================================================
```

### Direct Commands

```bash
# List experiments
experiment-analyst list

# Analyze specific question
experiment-analyst analyze "What changed between v1 and v2?"

# Get help
experiment-analyst help
```

### MCP Integration

Add to Claude Code settings (`~/.claude/settings.json`):

```json
{
  "mcpServers": {
    "experiment-analyst": {
      "command": "experiment-analyst-mcp",
      "cwd": "/path/to/ExperimentAnalyst"
    }
  }
}
```

MCP tools available:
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

## Supported Data Sources

- **Filesystem**: JSON, YAML, CSV files with auto-discovery
- **MLflow**: Direct integration with MLflow tracking server
- Extensible adapter system for custom sources
