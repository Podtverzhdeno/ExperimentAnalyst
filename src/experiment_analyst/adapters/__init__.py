"""Data source adapters for different experiment tracking systems."""

from experiment_analyst.adapters.base import AdapterRegistry
from experiment_analyst.adapters.filesystem_adapter import FileSystemAdapter
from experiment_analyst.adapters.mlflow_adapter import MLflowAdapter

# Auto-register adapters when module is imported
AdapterRegistry.register("filesystem", FileSystemAdapter)
AdapterRegistry.register("mlflow", MLflowAdapter)
