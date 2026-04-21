"""MLflow adapter for reading experiments from MLflow tracking server.

Uses MLflow Python API to connect to tracking server and read experiments.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

import mlflow
from mlflow.entities import Run
from mlflow.tracking import MlflowClient

from experiment_analyst.adapters.base import (
    DataSourceAdapter,
    Experiment,
    Version,
    VersionDetails,
)


class MLflowAdapter(DataSourceAdapter):
    """Adapter for reading experiments from MLflow tracking server."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize MLflow adapter.

        Args:
            config: Configuration with 'tracking_uri'.
        """
        super().__init__(config)

        tracking_uri = config.get("tracking_uri", "http://localhost:5000")
        mlflow.set_tracking_uri(tracking_uri)
        self.client = MlflowClient(tracking_uri)

    def list_experiments(self) -> List[Experiment]:
        """List all experiments from MLflow.

        Returns:
            List of Experiment objects.
        """
        mlflow_experiments = self.client.search_experiments()

        experiments = []
        for exp in mlflow_experiments:
            experiment = Experiment(
                experiment_id=exp.experiment_id,
                name=exp.name,
                tags=exp.tags or {},
                created_at=datetime.fromtimestamp(exp.creation_time / 1000)
                if exp.creation_time
                else None,
            )
            experiments.append(experiment)

        return experiments

    def get_versions(
        self, experiment_id: str, limit: Optional[int] = None
    ) -> List[Version]:
        """Get all runs (versions) for an experiment.

        Args:
            experiment_id: MLflow experiment ID.
            limit: Optional limit on number of runs.

        Returns:
            List of Version objects.
        """
        # Search runs in the experiment
        runs = self.client.search_runs(
            experiment_ids=[experiment_id],
            order_by=["start_time DESC"],
            max_results=limit or 1000,
        )

        versions = []
        for run in runs:
            version = self._run_to_version(run)
            versions.append(version)

        return versions

    def get_version_details(self, version_id: str) -> VersionDetails:
        """Get detailed information about a run.

        Args:
            version_id: MLflow run ID.

        Returns:
            VersionDetails object.
        """
        run = self.client.get_run(version_id)
        version = self._run_to_version(run)

        # Get metric history
        metric_history = {}
        for metric_key in run.data.metrics.keys():
            history = self.client.get_metric_history(version_id, metric_key)
            metric_history[metric_key] = [m.value for m in history]

        return VersionDetails(
            version=version,
            metric_history=metric_history,
        )

    def search_versions(
        self,
        experiment_id: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Version]:
        """Search for runs matching criteria.

        Args:
            experiment_id: Optional experiment ID to search within.
            filters: Optional filters in MLflow query format.

        Returns:
            List of matching Version objects.
        """
        # Build filter string for MLflow
        filter_string = ""
        if filters:
            filter_parts = []
            for key, value in filters.items():
                if key.startswith("metric."):
                    metric_name = key[7:]
                    filter_parts.append(f"metrics.{metric_name} = {value}")
                elif key.startswith("param."):
                    param_name = key[6:]
                    filter_parts.append(f"params.{param_name} = '{value}'")
            filter_string = " AND ".join(filter_parts)

        # Search runs
        experiment_ids = [experiment_id] if experiment_id else None
        runs = self.client.search_runs(
            experiment_ids=experiment_ids,
            filter_string=filter_string,
            max_results=1000,
        )

        versions = []
        for run in runs:
            version = self._run_to_version(run)
            versions.append(version)

        return versions

    def _run_to_version(self, run: Run) -> Version:
        """Convert MLflow Run to Version object.

        Args:
            run: MLflow Run object.

        Returns:
            Version object.
        """
        # Extract metrics
        metrics = {k: float(v) for k, v in run.data.metrics.items()}

        # Extract params
        params = dict(run.data.params)

        # Extract metadata
        metadata = {
            "run_name": run.info.run_name or run.info.run_id,
            "status": run.info.status,
            "start_time": datetime.fromtimestamp(run.info.start_time / 1000)
            if run.info.start_time
            else None,
            "end_time": datetime.fromtimestamp(run.info.end_time / 1000)
            if run.info.end_time
            else None,
            "artifact_uri": run.info.artifact_uri,
            "tags": dict(run.data.tags),
        }

        # Use run_id as version_id
        version_id = run.info.run_id

        # Try to get a better version name from tags
        if "mlflow.runName" in run.data.tags:
            version_id = run.data.tags["mlflow.runName"]
        elif run.info.run_name:
            version_id = run.info.run_name

        return Version(
            version_id=version_id,
            metrics=metrics,
            params=params,
            metadata=metadata,
            status=run.info.status,
        )
