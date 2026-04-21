"""CLI interface for ExperimentAnalyst.

Provides interactive command-line interface for experiment analysis.
"""

import sys
from typing import Optional

from experiment_analyst.orchestrator import analyze_experiment, analyze_experiment_stream
from experiment_analyst.adapters import AdapterRegistry
from experiment_analyst.utils.config import get_config


def list_experiments_cli(source_name: Optional[str] = None):
    """List all experiments."""
    config = get_config()

    if not source_name:
        source_name = config.data_sources.default

    source_config = config.data_sources.sources[source_name]
    adapter = AdapterRegistry.get_adapter(source_config.type, source_config.dict())

    experiments = adapter.list_experiments()

    print(f"\nFound {len(experiments)} experiments:\n")
    for exp in experiments:
        print(f"  • {exp.name} ({exp.experiment_id})")
        if exp.description:
            print(f"    {exp.description}")
        if exp.tags:
            print(f"    Tags: {', '.join(exp.tags)}")
        print()


def analyze_cli(query: str, experiment_id: Optional[str] = None, stream: bool = True):
    """Analyze experiment with query."""
    print(f"\nAnalyzing: {query}\n")

    if stream:
        # Stream intermediate results
        for state in analyze_experiment_stream(query=query, experiment_id=experiment_id):
            step = state.get("current_step", "")
            if step:
                print(f" {step}...")
    else:
        # Get final result
        result = analyze_experiment(query=query, experiment_id=experiment_id)

        # Print answer
        print("\n" + "="*80)
        print(result["answer"])
        print("="*80)

        # Print insights
        if result.get("insights"):
            print("\nKey Insights:")
            for insight in result["insights"]:
                print(f"  • {insight}")

        # Print recommendations
        if result.get("recommendations"):
            print("\nRecommendations:")
            for rec in result["recommendations"]:
                print(f"  • {rec}")

        # Print errors if any
        if result.get("errors"):
            print("\nErrors:")
            for error in result["errors"]:
                print(f"  • {error}")


def interactive_mode():
    """Run in interactive mode."""
    print("\n" + "="*80)
    print("ExperimentAnalyst - Interactive Mode")
    print("="*80)
    print("\nCommands:")
    print("  list                    - List all experiments")
    print("  analyze <query>         - Analyze with natural language query")
    print("  help                    - Show this help")
    print("  exit                    - Exit")
    print()

    while True:
        try:
            user_input = input("\n> ").strip()

            if not user_input:
                continue

            if user_input.lower() in ["exit", "quit", "q"]:
                print("\nGoodbye!")
                break

            if user_input.lower() == "help":
                print("\nCommands:")
                print("  list                    - List all experiments")
                print("  analyze <query>         - Analyze with natural language query")
                print("  help                    - Show this help")
                print("  exit                    - Exit")
                continue

            if user_input.lower() == "list":
                list_experiments_cli()
                continue

            if user_input.lower().startswith("analyze "):
                query = user_input[8:].strip()
                if query:
                    analyze_cli(query, stream=False)
                else:
                    print("Please provide a query after 'analyze'")
                continue

            # Default: treat as analyze query
            analyze_cli(user_input, stream=False)

        except KeyboardInterrupt:
            print("\n\nGoodbye!")
            break
        except Exception as e:
            print(f"\nError: {e}")


def main():
    """Main CLI entry point."""
    args = sys.argv[1:]

    if not args:
        # No arguments - run interactive mode
        interactive_mode()
        return

    command = args[0]

    if command == "list":
        list_experiments_cli()

    elif command == "analyze":
        if len(args) < 2:
            print("Usage: experiment-analyst analyze <query>")
            sys.exit(1)

        query = " ".join(args[1:])
        analyze_cli(query, stream=False)

    elif command == "interactive":
        interactive_mode()

    elif command == "help":
        print("\nExperimentAnalyst CLI")
        print("\nUsage:")
        print("  experiment-analyst                    - Interactive mode")
        print("  experiment-analyst list               - List all experiments")
        print("  experiment-analyst analyze <query>    - Analyze with query")
        print("  experiment-analyst interactive        - Interactive mode")
        print("  experiment-analyst help               - Show this help")
        print("\nExamples:")
        print("  experiment-analyst analyze 'Which version is better?'")
        print("  experiment-analyst analyze 'Compare v1 and v2'")
        print("  experiment-analyst list")

    else:
        print(f"Unknown command: {command}")
        print("Run 'experiment-analyst help' for usage")
        sys.exit(1)


if __name__ == "__main__":
    main()
