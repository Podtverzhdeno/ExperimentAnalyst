"""Base adapter interface for data sources.

This module defines the abstract interface that all data source adapters
must implement, along with common data models.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


# ============================================
# Data Models
# ============================================


@dataclass
class Version:
    """Represents a single experiment version/run.

    Attributes:
        version_id: Unique identifier for this version.
        metrics: Dictionary of metric names to values.
        params: Dictionary of parameter names to values.
        metadata: Additional metadata (timestamp, tags, etc.).
        artifacts: List of artifact file paths.
        status: Status of the run (completed, failed, running).
    """

    version_id: str
    metrics: Dict[str, float] = field(default_factory=dict)
    params: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    artifacts: List[str] = field(default_factory=list)
    status: str = "completed"

    @property
    def timestamp(self) -> Optional[datetime]:
        """Get timestamp from metadata if available."""
        ts = self.metadata.get("timestamp")
        if isinstance(ts, datetime):
            return ts
        elif isinstance(ts, str):
            try:
                return datetime.fromisoformat(ts)
            except ValueError:
                return None
        return None


@dataclass
class Experiment:
    """Represents an experiment (collection of versions).

    Attributes:
        experiment_id: Unique identifier for this experiment.
        name: Human-readable name.
        description: Optional description.
        tags: Dictionary of tags.
        created_at: Creation timestamp.
    """

    experiment_id: str
    name: str
    description: Optional[str] = None
    tags: Dict[str, str] = field(default_factory=dict)
    created_at: Optional[datetime] = None


@dataclass
class VersionDetails:
    """Detailed information about a version.

    Extends Version with additional details like metric history.
    """

    version: Version
    metric_history: Dict[str, List[float]] = field(default_factory=dict)
    logs: Optional[str] = None


# ============================================
# Base Adapter Interface
# ============================================


class DataSourceAdapter(ABC):
    """Abstract base class for data source adapters.

    All data source adapters (MLflow, FileSystem, etc.) must implement
    this interface.
    """

    def __init__(self, config: Dict[str, Any]):
        """Initialize adapter with configuration.

        Args:
            config: Configuration dictionary for this data source.
        """
        self.config = config

    @abstractmethod
    def list_experiments(self) -> List[Experiment]:
        """List all available experiments.

        Returns:
            List of Experiment objects.

        Raises:
            Exception: If listing fails.
        """
        pass

    @abstractmethod
    def get_versions(
        self, experiment_id: str, limit: Optional[int] = None
    ) -> List[Version]:
        """Get all versions for an experiment.

        Args:
            experiment_id: ID of the experiment.
            limit: Optional limit on number of versions to return.

        Returns:
            List of Version objects, sorted by timestamp (newest first).

        Raises:
            ValueError: If experiment not found.
        """
        pass

    @abstractmethod
    def get_version_details(self, version_id: str) -> VersionDetails:
        """Get detailed information about a specific version.

        Args:
            version_id: ID of the version.

        Returns:
            VersionDetails object.

        Raises:
            ValueError: If version not found.
        """
        pass

    @abstractmethod
    def search_versions(
        self,
        experiment_id: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Version]:
        """Search for versions matching criteria.

        Args:
            experiment_id: Optional experiment ID to search within.
            filters: Optional filters (e.g., {"metric.accuracy": ">0.9"}).

        Returns:
            List of matching Version objects.
        """
        pass

    def get_best_version(
        self,
        experiment_id: str,
        metric: str,
        mode: str = "max",
    ) -> Optional[Version]:
        """Get the best version based on a metric.

        Args:
            experiment_id: ID of the experiment.
            metric: Metric name to optimize.
            mode: "max" or "min" for optimization direction.

        Returns:
            Best Version object, or None if no versions found.
        """
        versions = self.get_versions(experiment_id)

        if not versions:
            return None

        # Filter versions that have the metric
        versions_with_metric = [v for v in versions if metric in v.metrics]

        if not versions_with_metric:
            return None

        # Find best
        if mode == "max":
            return max(versions_with_metric, key=lambda v: v.metrics[metric])
        else:
            return min(versions_with_metric, key=lambda v: v.metrics[metric])

    def compare_versions(self, version_ids: List[str]) -> Dict[str, Any]:
        """Compare multiple versions.

        Args:
            version_ids: List of version IDs to compare.

        Returns:
            Dictionary with comparison data.
        """
        versions = [self.get_version_details(vid).version for vid in version_ids]

        # Collect all metrics and params
        all_metrics = set()
        all_params = set()

        for version in versions:
            all_metrics.update(version.metrics.keys())
            all_params.update(version.params.keys())

        # Build comparison
        comparison = {
            "versions": [
                {
                    "version_id": v.version_id,
                    "metrics": v.metrics,
                    "params": v.params,
                    "timestamp": v.timestamp.isoformat() if v.timestamp else None,
                }
                for v in versions
            ],
            "all_metrics": sorted(all_metrics),
            "all_params": sorted(all_params),
        }

        return comparison


# ============================================
# Adapter Registry
# ============================================


class AdapterRegistry:
    """Registry for data source adapters."""

    _adapters: Dict[str, type] = {}

    @classmethod
    def register(cls, adapter_type: str, adapter_class: type):
        """Register an adapter class.

        Args:
            adapter_type: Type identifier (e.g., "mlflow", "filesystem").
            adapter_class: Adapter class (must inherit from DataSourceAdapter).
        """
        if not issubclass(adapter_class, DataSourceAdapter):
            raise ValueError(f"{adapter_class} must inherit from DataSourceAdapter")

        cls._adapters[adapter_type] = adapter_class

    @classmethod
    def get_adapter(cls, adapter_type: str, config: Dict[str, Any]) -> DataSourceAdapter:
        """Get an adapter instance.

        Args:
            adapter_type: Type identifier.
            config: Configuration for the adapter.

        Returns:
            Adapter instance.

        Raises:
            ValueError: If adapter type not registered.
        """
        if adapter_type not in cls._adapters:
            raise ValueError(
                f"Unknown adapter type: {adapter_type}. "
                f"Available: {list(cls._adapters.keys())}"
            )

        adapter_class = cls._adapters[adapter_type]
        return adapter_class(config)

    @classmethod
    def list_adapters(cls) -> List[str]:
        """List all registered adapter types.

        Returns:
            List of adapter type identifiers.
        """
        return list(cls._adapters.keys())
