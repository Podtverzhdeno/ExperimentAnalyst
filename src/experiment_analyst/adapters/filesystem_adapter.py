"""Filesystem adapter for reading experiments from local files.

Supports various file structures:
- Folder-based: v1/metrics.json, v2/metrics.json
- Filename-based: metrics_v1.json, metrics_v2.json
- Single file: all_results.json with array of versions
- CSV: results.csv with version column
"""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from experiment_analyst.adapters.base import (
    DataSourceAdapter,
    Experiment,
    Version,
    VersionDetails,
)
from experiment_analyst.utils.parsers import (
    detect_format,
    flatten_dict,
    get_nested_value,
    parse_csv,
    parse_file,
)


class FileSystemAdapter(DataSourceAdapter):
    """Adapter for reading experiments from filesystem."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize filesystem adapter.

        Args:
            config: Configuration with 'path' and optional 'structure'.
        """
        super().__init__(config)

        self.path = Path(config.get("path", "."))
        if not self.path.exists():
            raise ValueError(f"Path does not exist: {self.path}")

        self.structure = config.get("structure", "auto")

        # Cache for discovered structure
        self._structure_cache: Optional[Dict[str, Any]] = None

    def list_experiments(self) -> List[Experiment]:
        """List all experiments.

        For filesystem, we treat the root path as a single experiment.

        Returns:
            List with one Experiment.
        """
        return [
            Experiment(
                experiment_id=self.path.name,
                name=self.path.name,
                description=f"Filesystem experiment at {self.path}",
            )
        ]

    def get_versions(
        self, experiment_id: str, limit: Optional[int] = None
    ) -> List[Version]:
        """Get all versions from filesystem.

        Args:
            experiment_id: Ignored for filesystem (uses configured path).
            limit: Optional limit on number of versions.

        Returns:
            List of Version objects.
        """
        # If structure is explicitly configured, use it
        if self.structure != "auto":
            versions = self._read_explicit_structure()
        else:
            # Auto-discover structure by scanning all files
            if self._structure_cache is None:
                self._discover_structure()
            versions = self._read_discovered_structure()

        # Sort by timestamp (newest first)
        versions.sort(
            key=lambda v: v.timestamp if v.timestamp else "",
            reverse=True,
        )

        # Apply limit
        if limit:
            versions = versions[:limit]

        return versions

    def get_version_details(self, version_id: str) -> VersionDetails:
        """Get detailed information about a version.

        Args:
            version_id: ID of the version.

        Returns:
            VersionDetails object.
        """
        versions = self.get_versions("")
        version = next((v for v in versions if v.version_id == version_id), None)

        if not version:
            raise ValueError(f"Version not found: {version_id}")

        return VersionDetails(version=version)

    def search_versions(
        self,
        experiment_id: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Version]:
        """Search for versions matching filters.

        Args:
            experiment_id: Ignored for filesystem.
            filters: Optional filters (e.g., {"metric.accuracy": ">0.9"}).

        Returns:
            List of matching versions.
        """
        versions = self.get_versions("")

        if not filters:
            return versions

        # Simple filtering (can be enhanced)
        filtered = []
        for version in versions:
            match = True
            for key, value in filters.items():
                if key.startswith("metric."):
                    metric_name = key[7:]  # Remove "metric." prefix
                    if metric_name not in version.metrics:
                        match = False
                        break
                    # Simple comparison (can add >, <, etc.)
                    if version.metrics[metric_name] != value:
                        match = False
                        break
            if match:
                filtered.append(version)

        return filtered

    # ============================================
    # Auto-Discovery (Comprehensive Scanning)
    # ============================================

    def _discover_structure(self):
        """Discover structure by scanning all files comprehensively.

        Scans for:
        - All JSON/YAML/CSV files (any name)
        - Folder structures
        - Determines most likely pattern
        """
        # Scan all files recursively
        all_files = {
            "json": list(self.path.rglob("*.json")),
            "yaml": list(self.path.rglob("*.yaml")) + list(self.path.rglob("*.yml")),
            "csv": list(self.path.rglob("*.csv")),
        }

        # Get all subdirectories
        subdirs = [d for d in self.path.iterdir() if d.is_dir()]

        # Strategy 1: Check for folder-based structure
        # Look for ANY json/yaml files in subdirectories
        if subdirs:
            folders_with_files = []
            for subdir in subdirs:
                # Check if folder has any metric-like files
                has_files = (
                    list(subdir.glob("*.json"))
                    or list(subdir.glob("*.yaml"))
                    or list(subdir.glob("*.yml"))
                )
                if has_files:
                    folders_with_files.append(subdir)

            if folders_with_files:
                # Determine common metric file name
                metric_files = []
                for folder in folders_with_files:
                    for f in folder.iterdir():
                        if f.is_file() and f.suffix in [".json", ".yaml", ".yml"]:
                            metric_files.append(f.name)

                # Most common filename
                if metric_files:
                    from collections import Counter
                    most_common = Counter(metric_files).most_common(1)[0][0]

                    self._structure_cache = {
                        "type": "folder_based",
                        "metrics_file": most_common,
                        "folders": folders_with_files,
                    }
                    return

        # Strategy 2: Check for CSV files
        if all_files["csv"]:
            # Use first CSV found
            self._structure_cache = {
                "type": "csv",
                "file": all_files["csv"][0],
            }
            return

        # Strategy 3: Check for single JSON/YAML file with experiments
        for json_file in all_files["json"]:
            try:
                data = parse_file(json_file)

                # Case 1: Array at root
                if isinstance(data, list) and len(data) > 0:
                    self._structure_cache = {
                        "type": "single_file",
                        "file": json_file,
                        "format": "array",
                    }
                    return

                # Case 2: Dict with array inside
                if isinstance(data, dict):
                    for key, value in data.items():
                        if isinstance(value, list) and len(value) > 0:
                            # Check if list items look like experiments
                            if isinstance(value[0], dict):
                                self._structure_cache = {
                                    "type": "single_file",
                                    "file": json_file,
                                    "format": "dict",
                                    "experiments_key": key,
                                }
                                return
            except Exception:
                continue

        # Strategy 4: Check YAML files
        for yaml_file in all_files["yaml"]:
            try:
                data = parse_file(yaml_file)
                if isinstance(data, list) and len(data) > 0:
                    self._structure_cache = {
                        "type": "single_file",
                        "file": yaml_file,
                        "format": "array",
                    }
                    return
            except Exception:
                continue

        # No structure found
        raise ValueError(
            f"Could not detect experiment structure in {self.path}\n"
            f"Found files: {len(all_files['json'])} JSON, "
            f"{len(all_files['yaml'])} YAML, {len(all_files['csv'])} CSV\n"
            f"Subdirectories: {len(subdirs)}\n\n"
            "Please specify structure explicitly in config.yaml"
        )

    def _read_discovered_structure(self) -> List[Version]:
        """Read versions based on discovered structure."""
        structure_type = self._structure_cache.get("type")

        if structure_type == "folder_based":
            return self._read_folder_discovered()
        elif structure_type == "csv":
            return self._read_csv_discovered()
        elif structure_type == "single_file":
            return self._read_single_file_discovered()
        else:
            return []

    def _read_folder_discovered(self) -> List[Version]:
        """Read folder-based structure from discovered info."""
        metrics_file = self._structure_cache.get("metrics_file")
        folders = self._structure_cache.get("folders", [])

        versions = []
        for folder in folders:
            version_id = folder.name

            # Read metrics file
            metrics_path = folder / metrics_file
            if not metrics_path.exists():
                continue

            try:
                metrics_data = parse_file(metrics_path)
                metrics = self._extract_metrics(metrics_data)
            except Exception:
                continue

            # Try to find params file (any name with params/config/hparams)
            params = {}
            for f in folder.iterdir():
                if f.is_file() and any(
                    keyword in f.name.lower()
                    for keyword in ["param", "config", "hparam", "setting"]
                ):
                    try:
                        params_data = parse_file(f)
                        if isinstance(params_data, dict):
                            params = params_data
                            break
                    except Exception:
                        continue

            version = Version(
                version_id=version_id,
                metrics=metrics,
                params=params,
                metadata={"path": str(folder)},
            )
            versions.append(version)

        return versions

    def _read_csv_discovered(self) -> List[Version]:
        """Read CSV from discovered file."""
        csv_file = self._structure_cache.get("file")
        rows = parse_csv(csv_file)

        if not rows:
            return []

        versions = []
        for row in rows:
            # Find version ID - try common column names
            version_id = None
            for key in ["version", "id", "version_id", "run_id", "experiment_id"]:
                if key in row:
                    version_id = str(row[key])
                    break

            if not version_id:
                # Use first column
                version_id = str(row[list(row.keys())[0]])

            # Separate metrics (numeric) from params
            metrics = {}
            params = {}

            for key, value in row.items():
                if key in ["version", "id", "version_id", "run_id", "experiment_id"]:
                    continue
                if isinstance(value, (int, float)):
                    metrics[key] = float(value)
                else:
                    params[key] = value

            version = Version(
                version_id=version_id,
                metrics=metrics,
                params=params,
                metadata={"source": str(csv_file)},
            )
            versions.append(version)

        return versions

    def _read_single_file_discovered(self) -> List[Version]:
        """Read single file from discovered structure."""
        file_path = self._structure_cache.get("file")
        data = parse_file(file_path)

        format_type = self._structure_cache.get("format")

        if format_type == "array":
            experiments_list = data
        elif format_type == "dict":
            key = self._structure_cache.get("experiments_key")
            experiments_list = data.get(key, [])
        else:
            return []

        return self._parse_json_array(experiments_list)

    def _parse_json_array(self, experiments_list: List[Dict]) -> List[Version]:
        """Parse array of experiment dictionaries."""
        versions = []

        for exp_data in experiments_list:
            if not isinstance(exp_data, dict):
                continue

            # Try multiple keys for version ID
            version_id = None
            for key in ["version", "version_id", "id", "run_id", "name"]:
                if key in exp_data:
                    version_id = str(exp_data[key])
                    break

            if not version_id:
                version_id = f"v{len(versions) + 1}"

            # Extract metrics and params
            metrics = exp_data.get("metrics", {})
            params = exp_data.get("params", {}) or exp_data.get("parameters", {})

            # If metrics not nested, try to extract from root
            if not metrics:
                metrics = self._extract_metrics(exp_data)

            version = Version(
                version_id=version_id,
                metrics=metrics,
                params=params,
                metadata=exp_data.get("metadata", {}),
            )
            versions.append(version)

        return versions

    # ============================================
    # Explicit Structure Reading
    # ============================================

    def _read_explicit_structure(self) -> List[Version]:
        """Read versions using explicitly configured structure."""
        if not isinstance(self.structure, dict):
            raise ValueError("Explicit structure must be a dictionary")

        structure_type = self.structure.get("type")

        if structure_type == "folder_based":
            return self._read_folder_explicit()
        elif structure_type == "csv":
            return self._read_csv_explicit()
        elif structure_type == "single_file":
            return self._read_single_file_explicit()
        else:
            raise ValueError(f"Unknown structure type: {structure_type}")

    def _read_folder_explicit(self) -> List[Version]:
        """Read folder-based structure with explicit config."""
        metrics_file = self.structure.get("metrics_file", "metrics.json")
        params_file = self.structure.get("params_file", "params.json")

        versions = []
        subdirs = [d for d in self.path.iterdir() if d.is_dir()]

        for subdir in subdirs:
            metrics_path = subdir / metrics_file
            if not metrics_path.exists():
                continue

            metrics_data = parse_file(metrics_path)
            metrics = self._extract_metrics(metrics_data)

            params = {}
            params_path = subdir / params_file
            if params_path.exists():
                params = parse_file(params_path)

            version = Version(
                version_id=subdir.name,
                metrics=metrics,
                params=params,
                metadata={"path": str(subdir)},
            )
            versions.append(version)

        return versions

    def _read_csv_explicit(self) -> List[Version]:
        """Read CSV with explicit config."""
        csv_file = self.path / self.structure.get("file", "results.csv")
        return self._try_csv_convention()  # Same logic

    def _read_single_file_explicit(self) -> List[Version]:
        """Read single JSON file with explicit config."""
        json_file = self.path / self.structure.get("file", "experiments.json")
        data = parse_file(json_file)

        if isinstance(data, list):
            return self._parse_json_array(data)

        experiments_key = self.structure.get("experiments_key", "experiments")
        experiments_list = data.get(experiments_key, [])
        return self._parse_json_array(experiments_list)

    def _extract_metrics(self, data: Dict[str, Any]) -> Dict[str, float]:
        """Extract numeric metrics from data.

        Args:
            data: Dictionary that may contain metrics.

        Returns:
            Dictionary of metric names to values.
        """
        # If data is already flat and numeric, return it
        if all(isinstance(v, (int, float)) for v in data.values()):
            return {k: float(v) for k, v in data.items()}

        # Otherwise, flatten and extract numeric values
        flat = flatten_dict(data)
        metrics = {k: float(v) for k, v in flat.items() if isinstance(v, (int, float))}

        return metrics
