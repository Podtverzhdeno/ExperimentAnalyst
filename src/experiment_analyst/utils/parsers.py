"""File parsers for different data formats.

This module provides utilities for parsing JSON, CSV, YAML files
and extracting nested values from structured data.
"""

import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


# ============================================
# Format Detection
# ============================================


def detect_format(file_path: Path) -> str:
    """Detect file format based on extension.

    Args:
        file_path: Path to the file.

    Returns:
        Format string: 'json', 'csv', 'yaml', or 'unknown'.
    """
    suffix = file_path.suffix.lower()

    if suffix == ".json":
        return "json"
    elif suffix == ".csv":
        return "csv"
    elif suffix in [".yaml", ".yml"]:
        return "yaml"
    else:
        return "unknown"


# ============================================
# JSON Parser
# ============================================


def parse_json(file_path: Path) -> Dict[str, Any]:
    """Parse JSON file.

    Args:
        file_path: Path to JSON file.

    Returns:
        Parsed JSON data as dictionary.

    Raises:
        FileNotFoundError: If file doesn't exist.
        json.JSONDecodeError: If file is not valid JSON.
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in {file_path}: {e}")

    return data


# ============================================
# CSV Parser
# ============================================


def parse_csv(file_path: Path) -> List[Dict[str, Any]]:
    """Parse CSV file.

    Args:
        file_path: Path to CSV file.

    Returns:
        List of dictionaries, one per row.

    Raises:
        FileNotFoundError: If file doesn't exist.
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    rows = []
    with open(file_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Convert numeric strings to numbers
            converted_row = {}
            for key, value in row.items():
                converted_row[key] = _convert_value(value)
            rows.append(converted_row)

    return rows


def _convert_value(value: str) -> Any:
    """Convert string value to appropriate type.

    Args:
        value: String value from CSV.

    Returns:
        Converted value (int, float, bool, or str).
    """
    # Try int
    try:
        return int(value)
    except ValueError:
        pass

    # Try float
    try:
        return float(value)
    except ValueError:
        pass

    # Try bool
    if value.lower() in ["true", "false"]:
        return value.lower() == "true"

    # Return as string
    return value


# ============================================
# YAML Parser
# ============================================


def parse_yaml(file_path: Path) -> Dict[str, Any]:
    """Parse YAML file.

    Args:
        file_path: Path to YAML file.

    Returns:
        Parsed YAML data as dictionary.

    Raises:
        FileNotFoundError: If file doesn't exist.
        yaml.YAMLError: If file is not valid YAML.
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        try:
            data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML in {file_path}: {e}")

    return data if data is not None else {}


# ============================================
# Universal Parser
# ============================================


def parse_file(file_path: Path) -> Any:
    """Parse file based on its format.

    Automatically detects format and uses appropriate parser.

    Args:
        file_path: Path to file.

    Returns:
        Parsed data (dict for JSON/YAML, list for CSV).

    Raises:
        ValueError: If format is unknown or parsing fails.
    """
    format_type = detect_format(file_path)

    if format_type == "json":
        return parse_json(file_path)
    elif format_type == "csv":
        return parse_csv(file_path)
    elif format_type == "yaml":
        return parse_yaml(file_path)
    else:
        raise ValueError(f"Unknown file format: {file_path.suffix}")


# ============================================
# Nested Value Extraction
# ============================================


def get_nested_value(data: Dict[str, Any], path: str, default: Any = None) -> Any:
    """Get value from nested dictionary using dot notation.

    Args:
        data: Dictionary to extract from.
        path: Dot-separated path (e.g., "metrics.train.accuracy").
        default: Default value if path not found.

    Returns:
        Value at the path, or default if not found.

    Examples:
        >>> data = {"metrics": {"train": {"accuracy": 0.95}}}
        >>> get_nested_value(data, "metrics.train.accuracy")
        0.95
        >>> get_nested_value(data, "metrics.test.loss", default=0.0)
        0.0
    """
    if not path:
        return data

    keys = path.split(".")
    current = data

    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return default

    return current


def set_nested_value(data: Dict[str, Any], path: str, value: Any) -> None:
    """Set value in nested dictionary using dot notation.

    Args:
        data: Dictionary to modify.
        path: Dot-separated path (e.g., "metrics.train.accuracy").
        value: Value to set.

    Examples:
        >>> data = {}
        >>> set_nested_value(data, "metrics.train.accuracy", 0.95)
        >>> data
        {'metrics': {'train': {'accuracy': 0.95}}}
    """
    if not path:
        return

    keys = path.split(".")
    current = data

    # Navigate to the parent of the target key
    for key in keys[:-1]:
        if key not in current:
            current[key] = {}
        current = current[key]

    # Set the value
    current[keys[-1]] = value


# ============================================
# Data Validation
# ============================================


def is_numeric_dict(data: Dict[str, Any]) -> bool:
    """Check if dictionary contains mostly numeric values.

    Useful for detecting metrics vs parameters.

    Args:
        data: Dictionary to check.

    Returns:
        True if >50% of values are numeric.
    """
    if not data:
        return False

    numeric_count = sum(1 for v in data.values() if isinstance(v, (int, float)))
    total_count = len(data)

    return numeric_count / total_count > 0.5


def flatten_dict(data: Dict[str, Any], parent_key: str = "", sep: str = ".") -> Dict[str, Any]:
    """Flatten nested dictionary.

    Args:
        data: Dictionary to flatten.
        parent_key: Prefix for keys.
        sep: Separator for nested keys.

    Returns:
        Flattened dictionary.

    Examples:
        >>> data = {"metrics": {"train": {"accuracy": 0.95}}}
        >>> flatten_dict(data)
        {'metrics.train.accuracy': 0.95}
    """
    items = []

    for key, value in data.items():
        new_key = f"{parent_key}{sep}{key}" if parent_key else key

        if isinstance(value, dict):
            items.extend(flatten_dict(value, new_key, sep=sep).items())
        else:
            items.append((new_key, value))

    return dict(items)
