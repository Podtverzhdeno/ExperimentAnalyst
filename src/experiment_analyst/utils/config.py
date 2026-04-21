"""Configuration loader for ExperimentAnalyst.

This module handles loading and validating configuration from:
- config.yaml file
- Environment variables (.env)
- Default values
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from dotenv import load_dotenv, find_dotenv
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


# Load .env file from project root or current directory
load_dotenv(find_dotenv(usecwd=True))


# ============================================
# Pydantic Models for Configuration
# ============================================


class ProviderConfig(BaseModel):
    """Configuration for a single LLM provider."""

    api_key: Optional[str] = None
    base_url: Optional[str] = None
    models: Dict[str, str] = Field(default_factory=dict)


class LLMConfig(BaseModel):
    """LLM configuration."""

    default_provider: str = Field(
        default_factory=lambda: os.getenv("DEFAULT_LLM_PROVIDER", "openrouter"),
        description="Default LLM provider to use (can be overridden via DEFAULT_LLM_PROVIDER env var)"
    )
    providers: Dict[str, ProviderConfig] = Field(default_factory=dict)
    node_assignments: Dict[str, str] = Field(
        default_factory=lambda: {"comparator": "light", "explainer": "full"}
    )


class DataSourceConfig(BaseModel):
    """Configuration for a single data source."""

    type: str  # filesystem, mlflow, custom
    path: Optional[str] = None
    tracking_uri: Optional[str] = None
    structure: Any = "auto"  # Can be string or dict


class DataSourcesConfig(BaseModel):
    """Data sources configuration."""

    default: Optional[str] = None  # Auto-select first available if not specified
    sources: Dict[str, DataSourceConfig] = Field(default_factory=dict)

    def get_default_source(self) -> str:
        """Get default data source name.

        Returns the configured default, or the first available source.

        Raises:
            ValueError: If no data sources are configured.
        """
        if self.default:
            return self.default

        if self.sources:
            return next(iter(self.sources.keys()))

        raise ValueError("No data sources configured")


class AutoDiscoveryConfig(BaseModel):
    """Auto-discovery configuration."""

    enabled: bool = True
    scan_depth: int = 3
    metric_files: List[str] = Field(
        default_factory=lambda: [
            "**/metrics.json",
            "**/results.json",
            "**/eval_results.json",
        ]
    )
    param_files: List[str] = Field(
        default_factory=lambda: ["**/params.json", "**/config.yaml", "**/config.json"]
    )
    version_patterns: List[str] = Field(
        default_factory=lambda: [
            "v{major}.{minor}.{patch}",
            "version_{number}",
            "run_{timestamp}",
        ]
    )
    confidence_threshold: float = 0.8
    use_llm_inference: bool = True


class HumanReviewThresholds(BaseModel):
    """Thresholds for triggering human review."""

    metric_difference_percent: float = 1.0
    conflicting_metrics: bool = True
    low_confidence: float = 0.7


class HumanReviewConfig(BaseModel):
    """Human-in-the-loop configuration."""

    mode: str = "review_on_threshold"  # auto_approve, review_on_threshold, always_review
    thresholds: HumanReviewThresholds = Field(default_factory=HumanReviewThresholds)
    timeout_seconds: Optional[int] = 300
    notifications: Dict[str, Any] = Field(
        default_factory=lambda: {"enabled": True, "channels": ["terminal"]}
    )


class CacheConfig(BaseModel):
    """Cache configuration."""

    enabled: bool = True
    directory: str = ".experiment_analyst"
    ttl: Optional[int] = 3600  # seconds


class LoggingConfig(BaseModel):
    """Logging configuration."""

    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


class Config(BaseModel):
    """Main configuration model."""

    llm: LLMConfig = Field(default_factory=LLMConfig)
    data_sources: DataSourcesConfig = Field(default_factory=DataSourcesConfig)
    auto_discovery: AutoDiscoveryConfig = Field(default_factory=AutoDiscoveryConfig)
    human_review: HumanReviewConfig = Field(default_factory=HumanReviewConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)


# ============================================
# Configuration Loading
# ============================================


def _substitute_env_vars(data: Any) -> Any:
    """Recursively substitute environment variables in config.

    Replaces ${VAR_NAME} with os.getenv("VAR_NAME").
    """
    if isinstance(data, dict):
        return {key: _substitute_env_vars(value) for key, value in data.items()}
    elif isinstance(data, list):
        return [_substitute_env_vars(item) for item in data]
    elif isinstance(data, str):
        # Replace ${VAR_NAME} or ${VAR_NAME:default}
        if data.startswith("${") and data.endswith("}"):
            var_expr = data[2:-1]  # Remove ${ and }
            if ":" in var_expr:
                var_name, default = var_expr.split(":", 1)
                return os.getenv(var_name, default)
            else:
                return os.getenv(var_expr, data)
        return data
    else:
        return data


def find_config_file() -> Optional[Path]:
    """Find config.yaml file.

    Searches in:
    1. Current directory
    2. config/ subdirectory
    3. Parent directory
    """
    search_paths = [
        Path.cwd() / "config.yaml",
        Path.cwd() / "config" / "config.yaml",
        Path.cwd().parent / "config.yaml",
        Path.cwd().parent / "config" / "config.yaml",
    ]

    for path in search_paths:
        if path.exists():
            return path

    return None


def load_config(config_path: Optional[Path] = None) -> Config:
    """Load configuration from file and environment variables.

    Args:
        config_path: Optional path to config.yaml. If None, searches automatically.

    Returns:
        Config object with loaded configuration.
    """
    # Find config file
    if config_path is None:
        config_path = find_config_file()

    # Load config from file
    if config_path and config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config_data = yaml.safe_load(f)

        # Substitute environment variables
        config_data = _substitute_env_vars(config_data)
    else:
        # Use default config
        config_data = {}

    # Create Config object (with validation)
    config = Config(**config_data)

    return config


# ============================================
# Singleton Instance
# ============================================

_config_instance: Optional[Config] = None


def get_config() -> Config:
    """Get the global configuration instance.

    Loads config on first call, returns cached instance on subsequent calls.
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = load_config()
    return _config_instance


def reset_config():
    """Reset the global configuration instance.

    Useful for testing.
    """
    global _config_instance
    _config_instance = None
